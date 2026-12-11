#!/usr/bin/env python3
"""ONTAP-side setup for the S3 Access Points copy-test environment.

Runs ON THE CLIENT INSTANCE (sent by setup-ontap.sh through Systems Manager Run Command), because
the file system management endpoint is reachable only from inside the VPC. Standard library only.

Idempotent: every object is looked up first and created only when missing.
Passwords are read from Secrets Manager on the instance and never printed.
"""

import argparse
import base64
import json
import os
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

CTX = ssl._create_unverified_context()  # the management endpoint presents a self-signed certificate


def secret(name, region):
    out = subprocess.run(
        ["aws", "secretsmanager", "get-secret-value", "--secret-id", name, "--region", region,
         "--query", "SecretString", "--output", "text"],
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out)


class Ontap:
    def __init__(self, host, user, password):
        self.base = "https://%s/api" % host
        token = base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
        self.headers = {"Authorization": "Basic " + token, "Content-Type": "application/json"}

    def call(self, method, path, body=None):
        sep = "&" if "?" in path else "?"
        if method != "GET":
            path += sep + "return_timeout=120"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + "/" + path, data=data, headers=self.headers, method=method)
        try:
            with urllib.request.urlopen(req, context=CTX, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            detail = e.read().decode()[:400]
            raise SystemExit("ONTAP refused %s %s: HTTP %s %s" % (method, path.split("?")[0], e.code, detail))

    def records(self, path):
        return self.call("GET", path).get("records", [])


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mgmt", required=True, help="file system management DNS name")
    ap.add_argument("--svm", required=True)
    ap.add_argument("--nfs-host", required=True, help="SVM NFS/SMB DNS name")
    ap.add_argument("--region", required=True)
    ap.add_argument("--secret-fsx", required=True)
    ap.add_argument("--secret-smb", help="required unless --skip-smb")
    ap.add_argument("--skip-smb", action="store_true",
                    help="existing SVM: create no SMB server, local user, share or name mapping")
    ap.add_argument("--cifs-name", default="CTSMBSRV")
    ap.add_argument("--workgroup", default="CTSMB")
    ap.add_argument("--verify", action="store_true", help="also mount NFS and SMB and write one file each")
    a = ap.parse_args()

    fsx = secret(a.secret_fsx, a.region)
    if not a.skip_smb and not a.secret_smb:
        raise SystemExit("--secret-smb is required unless --skip-smb")
    smb = None if a.skip_smb else secret(a.secret_smb, a.region)
    o = Ontap(a.mgmt, fsx["username"], fsx["password"])
    svm = {"name": a.svm}

    version = o.call("GET", "cluster?fields=version")["version"]["full"]
    print("ONTAP: %s" % version)
    if a.skip_smb:
        print("existing SVM %s: no SMB server, local user, share or name mapping created" % a.svm)
        print_volume_uuids(o, a.svm)
        if a.verify:
            verify(a, None)
        return

    if not o.records("protocols/cifs/services?svm.name=%s" % a.svm):
        o.call("POST", "protocols/cifs/services",
               {"svm": svm, "name": a.cifs_name, "workgroup": a.workgroup, "enabled": True})
        print("created SMB server %s in workgroup %s" % (a.cifs_name, a.workgroup))
    else:
        print("SMB server exists")

    if not o.records("protocols/cifs/local-users?svm.name=%s&name=*%s" % (a.svm, smb["username"])):
        o.call("POST", "protocols/cifs/local-users",
               {"svm": svm, "name": smb["username"], "password": smb["password"], "account_disabled": False})
        print("created local SMB user %s" % smb["username"])
    else:
        print("local SMB user exists")

    for share, path in (("ct_dsnfs", "/ct_dsnfs"), ("ct_ntfs", "/ct_ntfs")):
        if not o.records("protocols/cifs/shares?svm.name=%s&name=%s" % (a.svm, share)):
            o.call("POST", "protocols/cifs/shares",
                   {"svm": svm, "name": share, "path": path,
                    "acls": [{"permission": "full_control", "type": "windows", "user_or_group": "Everyone"}]})
            print("created share %s" % share)
        else:
            print("share exists: %s" % share)

    pattern = "%s\\\\%s" % (a.cifs_name, smb["username"])
    q = urllib.parse.urlencode({"svm.name": a.svm, "direction": "win_unix", "index": 1})
    if not o.records("name-services/name-mappings?" + q):
        o.call("POST", "name-services/name-mappings",
               {"svm": svm, "direction": "win_unix", "index": 1, "pattern": pattern, "replacement": "root"})
        print("created name mapping win_unix 1: %s -> root" % pattern)
    else:
        print("name mapping win_unix 1 exists")

    print_volume_uuids(o, a.svm)
    if a.verify:
        verify(a, smb)


def print_volume_uuids(o, svm_name):
    """Print each volume's UUID. Other tools ask for it (for example the VolumeUuid parameter of the
    archive-verify-delete pattern) and only the ONTAP REST API returns it. Read-only: a failure here
    must not fail the setup."""
    try:
        records = o.records("storage/volumes?svm.name=%s&fields=name,uuid" % svm_name)
    except SystemExit as e:
        print("could not read the volume UUIDs (the setup itself is unaffected): %s" % e)
        return
    for rec in sorted(records, key=lambda r: r.get("name", "")):
        print("volume UUID: %s %s" % (rec.get("name"), rec.get("uuid")))


def verify(a, smb):
    ok = True
    for vol in ("ct_dsnfs", "ct_src"):
        mp = "/mnt/" + vol
        os.makedirs(mp, exist_ok=True)
        if run(["mountpoint", "-q", mp]).returncode != 0:
            r = run(["mount", "-t", "nfs", "-o", "nfsvers=4.1", "%s:/%s" % (a.nfs_host, vol), mp])
            if r.returncode != 0:
                print("NFS mount FAILED %s: %s" % (vol, r.stderr.strip()[:200]))
                ok = False
                continue
        probe = os.path.join(mp, ".copytest-probe")
        with open(probe, "w") as f:
            f.write("probe\n")
        print("NFS mount and write OK: %s (%s)" % (vol, run(["findmnt", "-no", "FSTYPE,OPTIONS", mp]).stdout.split(",")[0].strip()))
        os.remove(probe)
    if smb is None:
        if not ok:
            sys.exit(1)
        return
    mp = "/mnt/ct_ntfs"
    os.makedirs(mp, exist_ok=True)
    cred = "/root/.copytest-smb-cred"
    with open(cred, "w") as f:
        os.chmod(cred, 0o600)
        f.write("username=%s\npassword=%s\ndomain=%s\n" % (smb["username"], smb["password"], a.cifs_name))
    try:
        if run(["mountpoint", "-q", mp]).returncode != 0:
            r = run(["mount", "-t", "cifs", "//%s/ct_ntfs" % a.nfs_host, mp, "-o", "credentials=%s,vers=3.0" % cred])
            if r.returncode != 0:
                print("SMB mount FAILED: %s" % r.stderr.strip()[:200])
                ok = False
        if run(["mountpoint", "-q", mp]).returncode == 0:
            probe = os.path.join(mp, ".copytest-probe")
            with open(probe, "w") as f:
                f.write("probe\n")
            os.remove(probe)
            print("SMB mount and write OK: ct_ntfs")
    finally:
        os.remove(cred)
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
