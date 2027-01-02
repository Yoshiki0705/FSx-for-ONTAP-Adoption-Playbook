#!/usr/bin/env python3
"""ONTAP-side configuration and checks for the ARP EMS mail verification.

Runs ON the mail host (same VPC as the file system), as root, through SSM Run Command.
Uses the ONTAP REST private CLI pass-through as fsxadmin; the password is read from Secrets Manager
on this host only and is never printed or written to disk.  Test data only.

Environment (written to /etc/arp-verify.env by run.sh, or exported):
  AWS_REGION  SECRET_ID  MGMT_DNS  SVM_NAME  ARP_VOLUMES (comma list)  MAIL_HOST_IP  [RELAY_IP]

Sub-commands:
  setup | p1 | p2-prepare | p2-run | p2-observe <iso-until> | p2-collect
  check-dns | check-dns-config | check-tls-relay | check-imap | diag | auth-tests | dns-tests | unreachable | syslog-stall | syslog-capture | tcpdump-probe | restore-attempt | fetch <file> <offset> <len> | pack
  ems-rest-native | ems-catalog | ems-names <name...> | ems-find <pattern...> | ems-snmp | ems-hostname | ems-cwl-syslog
  gen-probe <name...> | gen-deliver <name...> | cli-get <path...> | role-cmds <word...>
  Multi-AZ (STANDBY_IP set): sink <seconds> | maz-dual <minutes> | maz-check <minutes> | gen-node | mail-node <MAIL_HOST_IP|STANDBY_IP>
  | wh-node <MAIL_HOST_IP|STANDBY_IP> | dest-check | host-capture | ems-cleanup | ems-reset-probe
  cli-get accepts ^ in place of & in a query, because & would split the SSM shell line
"""
import base64, collections, datetime, email, glob, imaplib, json, os, random, re, socket, ssl
import subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request

EVID = "/var/tmp/evidence"
os.makedirs(EVID, exist_ok=True)


def load_env():
    env = {}
    try:
        for line in open("/etc/arp-verify.env"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k] = v
    except FileNotFoundError:
        pass
    env.update({k: v for k, v in os.environ.items() if k in (
        "AWS_REGION", "SECRET_ID", "MGMT_DNS", "SVM_NAME", "ARP_VOLUMES", "MAIL_HOST_IP", "RELAY_IP", "WEBHOOK_URL", "VPCE_IP", "VPCE_DNS", "STANDBY_IP")})
    return env


ENV = load_env()
SVM = ENV.get("SVM_NAME", "arpsvm")
VOLS = [v for v in ENV.get("ARP_VOLUMES", "").split(",") if v]
LOGFILE = None


def ts():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def out(msg=""):
    line = msg if isinstance(msg, str) else json.dumps(msg, ensure_ascii=False)
    print(line, flush=True)
    if LOGFILE:
        with open(LOGFILE, "a") as f:
            f.write(line + "\n")


class Ontap:
    """REST private CLI pass-through. Stops after a single HTTP 401 (a wrong password must not be retried)."""
    LOCK = "/var/tmp/ontap.lock401"

    def __init__(self):
        if os.path.exists(self.LOCK):
            raise SystemExit("locked after an earlier HTTP 401; fix the password first")
        raw = subprocess.check_output([
            "aws", "secretsmanager", "get-secret-value", "--secret-id", ENV["SECRET_ID"],
            "--region", ENV["AWS_REGION"], "--query", "SecretString", "--output", "text"])
        self._auth = "Basic " + base64.b64encode(("fsxadmin:" + json.loads(raw)["password"]).encode()).decode()
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE

    def call(self, method, path, query="", body=None, show=True):
        if path.startswith("NATIVE:"):   # the documented REST API (/api/<path>), not the private CLI passthrough
            url = "https://%s/api/%s" % (ENV["MGMT_DNS"], path[7:]) + (("?" + query) if query else "")
        else:
            url = "https://%s/api/private/cli/%s" % (ENV["MGMT_DNS"], path) + (("?" + query) if query else "")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, method=method, data=data)
        req.add_header("Authorization", self._auth)
        req.add_header("Content-Type", "application/json")
        t0 = ts()
        try:
            r = urllib.request.urlopen(req, context=self.ctx, timeout=120)
            code, txt = r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            code, txt = e.code, e.read().decode()
        except Exception as e:  # connection error / timeout
            code, txt = 0, json.dumps({"connection_error": str(e)})
        if code == 401:
            open(self.LOCK, "w").write("1")
        try:
            j = json.loads(txt)
        except Exception:
            j = {"raw": txt}
        if show:
            out("# %s %s %s%s%s -> HTTP %s" % (t0, method, path, ("?" + query) if query else "",
                                               (" " + json.dumps(body)) if body else "", code))
            recs = j.get("records") if isinstance(j, dict) else None
            if recs is not None:
                for rec in recs:
                    out(json.dumps(rec, ensure_ascii=False))
                out("num_records: %s" % j.get("num_records"))
            elif j not in ({}, None):
                out(json.dumps(j, ensure_ascii=False))
        return code, j


def ems(o, since, show=True):
    code, j = o.call("GET", "event/log", "severity=*&message-name=*arw*&time=>%s&fields=time,node,seqnum,severity,message-name,event" % since, show=False)
    recs = sorted(j.get("records", []), key=lambda r: r["time"])
    if show:
        for r in recs:
            out("EMS %s %s seq=%s %s %s" % (r["time"], r["node"][-3:], r["seqnum"], r["severity"], r["message_name"]))
    return recs


def history(o, dest):
    code, j = o.call("GET", "event/notification/history", "destination=%s&fields=time,node,seqnum,severity,message-name" % dest, show=False)
    recs = sorted(j.get("records", []), key=lambda r: r["time"])
    for r in recs:
        out("HISTORY[%s] %s %s seq=%s %s" % (dest, r["time"], r["node"][-3:], r["seqnum"], r["message_name"]))
    return recs


def mailbox_dump(label=""):
    out("== MAILBOX %s (Maildir of the test user; messages by file time)" % label)
    files = glob.glob("/home/arp-test/Maildir/new/*") + glob.glob("/home/arp-test/Maildir/cur/*")
    files.sort(key=os.path.getmtime)
    for f in files:
        m = email.message_from_binary_file(open(f, "rb"))
        body = m.get_payload()
        seq = re.search(r"Sequence#:\s*(\d+)", body if isinstance(body, str) else "")
        mt = datetime.datetime.fromtimestamp(os.path.getmtime(f), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        out("MSG file_time=%s subject=%r sequence=%s return_path=%s" % (
            mt, m.get("Subject"), seq.group(1) if seq else None, m.get("Return-Path")))
        for rcv in m.get_all("Received") or []:
            out("    Received: " + " ".join(rcv.split())[:200])
    try:
        log = open("/var/log/postfix.log").read().splitlines()
        keep = [l for l in log if re.search(r"connect from|disconnect from|queued as|status=sent|NOQUEUE|TLS connection established|STARTTLS|Anonymous TLS|sasl_method|authentication failed|warning", l)
                and "localhost[127.0.0.1]" not in l and not re.search(r"AUTH |< .*: [A-Za-z0-9+/=]{12,}$|334 ", l)]
        out("== POSTFIX (connect / reply / delivery; local control excluded)")
        for l in keep:
            out("  " + l[:230])
    except FileNotFoundError:
        pass


def set_mail_server(o, target, attempts=4, settle=15):
    for a in range(1, attempts + 1):
        t = time.time()
        code, j = o.call("PATCH", "event/config", body={"mail_server": target, "mail_from": "arp-test@arp-test.local"})
        out("set_mail_server attempt=%d target=%s http=%s elapsed=%.1fs" % (a, target.split(":")[0] if "compute.internal" not in target else "<hostname>:25", code, time.time() - t))
        if code == 200:
            time.sleep(settle)   # the new server is used a few seconds after the setting is accepted
            return True
        time.sleep(30)
    return False


def gen_event(o, name, values, show=True):
    code, j = o.call("POST", "event/generate", body={"message_name": name, "values": values}, show=show)
    return code == 200


def U(n, base="00000000-0000-0000-0000-0000000000"):
    return "%s%02x" % (base, n)


# --------------------------------------------------------------------------- phases
def phase_setup(o):
    out("## environment (UTC %s)" % ts())
    code, j = o.call("GET", "version", "fields=version")
    out("## before"); o.call("GET", "event/config"); o.call("GET", "event/notification"); o.call("GET", "event/notification/destination")
    out("## SMTP server (cluster-wide setting) -> mail host, direct (no relay)")
    ok = set_mail_server(o, ENV["MAIL_HOST_IP"] + ":25")
    out("## destination, exact-match filter, notification")
    o.call("POST", "event/notification/destination", body={"name": "arp-mail-box", "email": "arp-test@arp-test.local"})
    o.call("POST", "event/filter", body={"filter_name": "callhome-only"})
    o.call("POST", "event/filter/test", body={"filter_name": "callhome-only"})
    o.call("POST", "event/filter/rule/add", body={"filter_name": "callhome-only", "type": "include", "message_name": "callhome.arw.activity.seen"})
    o.call("GET", "event/filter", "filter-name=callhome-only&fields=position,type,message-name,severity,snmp-trap-type")
    o.call("POST", "event/filter/test", body={"filter_name": "callhome-only"})
    o.call("POST", "event/notification", body={"filter_name": "callhome-only", "destinations": ["arp-mail-box"]})
    o.call("GET", "event/notification", "fields=filter-name,destinations")
    o.call("GET", "event/config")
    out("SETUP_DONE %s smtp_ok=%s" % (ts(), ok))


def phase_p1(o):
    t0 = ts()
    out("P1_START %s" % t0)
    out("-- positive: callhome.arw.activity.seen (event generate)")
    gen_event(o, "callhome.arw.activity.seen", ["P1-positive", "p1vol", U(1), "p1svm", U(0xb1)])
    time.sleep(30)
    out("-- negative: arw.volume.state")
    gen_event(o, "arw.volume.state", ["enabled", "p1negvol", U(2), "p1svm", U(0xb1)])
    out("-- extra negatives (only counted when EMS recorded them)")
    gen_event(o, "arw.snapshot.created", ["p1negvol", U(3), "p1svm", U(0xb1), "10:12", "P1-extra-negative"])
    gen_event(o, "arw.new.file.extn.seen", ["p1ext", "p1negvol", U(3), "p1svm", U(0xb1), "10:12:00"])
    gen_event(o, "arw.vserver.state", ["enabled", "p1svm", U(0xb1)])
    out("P1_LAST_EXPLICIT_EVENT %s ; observing 11 minutes" % ts())
    time.sleep(660)
    out("P1_COLLECT %s" % ts())
    recs = ems(o, t0)
    hist = history(o, "arp-mail-box")
    out("EMS_RECORDED=%d HISTORY_RECORDED=%d" % (len(recs), len(hist)))
    mailbox_dump("after P1")


def phase_p2_prepare(o):
    out("P2_PREPARE %s" % ts())
    code, j = o.call("GET", "network/interface", "vserver=%s&fields=lif,address,service-policy" % SVM)
    nfs = [r["address"] for r in j.get("records", []) if r.get("service_policy") == "default-data-files"]
    if not nfs:
        raise SystemExit("no NFS data LIF found for %s" % SVM)
    for v in VOLS:
        o.call("POST", "security/anti-ransomware/volume/enable", body={"vserver": SVM, "volume": v})
        c, ev = o.call("GET", "security/anti-ransomware/volume/event-log", "vserver=%s&volume=%s&fields=is-enabled-on-new-file-extension-seen,is-enabled-on-snapshot-copy-creation" % (SVM, v))
        os.makedirs("/mnt/" + v, exist_ok=True)
        r = subprocess.run(["mount", "-t", "nfs", "-o", "vers=4.1", "%s:/%s" % (nfs[0], v), "/mnt/" + v], capture_output=True, text=True)
        out("mount %s rc=%s %s" % (v, r.returncode, r.stderr.strip()[:100]))
    o.call("GET", "security/anti-ransomware/volume", "vserver=%s&fields=state,attack-probability" % SVM)
    o.call("GET", "security/anti-ransomware/volume/attack-detection-parameters", "vserver=%s&volume=%s&fields=high-entropy-data-surge-notify-percentage,never-seen-before-file-extn-count-notify-threshold,never-seen-before-file-extn-duration-in-hours" % (SVM, VOLS[0]))
    out("P2_ARP_ENABLED %s" % ts())


def gen_files(root, n=3000, size=4096, seed=11):
    random.seed(seed)
    words = "alpha beta gamma delta storage volume report invoice quarterly summary note memo draft client order ledger".split()
    base = " ".join(random.choice(words) for _ in range(2000)).encode()
    for i in range(n):
        d = os.path.join(root, "dir%02d" % (i % 30))
        os.makedirs(d, exist_ok=True)
        off = random.randrange(0, len(base))
        data = (base[off:] + base[:off])
        data = (data * (size // len(data) + 1))[:size]
        ext = random.choice(["txt", "csv", "json", "log", "md"])
        with open(os.path.join(d, "doc%05d.%s" % (i, ext)), "wb") as f:
            f.write(data)


def encrypt_all(root):
    for dp, dn, fn in os.walk(root):
        for name in sorted(fn):
            src = os.path.join(dp, name)
            dst = os.path.splitext(src)[0] + ".arpx7"
            subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-pass", "pass:arp-test-only", "-in", src, "-out", dst], check=True)
            os.remove(src)


def phase_p2_run(o):
    times = {}
    for idx, v in enumerate(VOLS):
        root = "/mnt/%s/d" % v
        gen_files(root, seed=11 + idx)
        subprocess.run(["sync"])
        times[v] = {"gen_end": ts()}
        out("P2_GEN_END %s %s" % (v, times[v]["gen_end"]))
        time.sleep(120)
        times[v]["encrypt_start"] = ts()
        out("P2_ENCRYPT_START %s %s" % (v, times[v]["encrypt_start"]))
        encrypt_all(root)
        subprocess.run(["sync"])
        times[v]["encrypt_end"] = ts()
        out("P2_ENCRYPT_END %s %s" % (v, times[v]["encrypt_end"]))
    json.dump(times, open(EVID + "/p2_times.json", "w"), indent=1)


def phase_p2_observe(o, until):
    t_start = None
    try:
        t_start = json.load(open(EVID + "/p2_times.json"))[VOLS[0]]["encrypt_start"]
    except Exception:
        t_start = ts()
    out("P2_OBSERVE_UNTIL %s" % until)
    while ts() < until:
        out("## %s" % ts())
        o.call("GET", "security/anti-ransomware/volume", "vserver=%s&fields=state,attack-probability" % SVM)
        ems(o, t_start)
        time.sleep(180)
    out("P2_OBSERVATION_END %s" % ts())


def phase_p2_collect(o):
    t_start = min(v["encrypt_start"] for v in json.load(open(EVID + "/p2_times.json")).values())
    out("P2_COLLECT %s (EMS since first encryption start %s)" % (ts(), t_start))
    ems(o, t_start)
    history(o, "arp-mail-box")
    o.call("GET", "event/notification", "fields=filter-name,destinations")
    for v in VOLS:
        o.call("GET", "security/anti-ransomware/volume/event-log", "vserver=%s&volume=%s&fields=is-enabled-on-new-file-extension-seen,is-enabled-on-snapshot-copy-creation" % (SVM, v))
    o.call("GET", "security/anti-ransomware/volume", "vserver=%s&fields=state,attack-probability,attack-timeline,attack-detected-by" % SVM)
    o.call("GET", "volume/snapshot", "vserver=%s&snapshot=Anti_ransomware*&fields=volume,snapshot,create-time" % SVM)
    mailbox_dump("after P2")


def imds(path):
    tok = subprocess.check_output(["curl", "-s", "-X", "PUT", "http://169.254.169.254/latest/api/token", "-H", "X-aws-ec2-metadata-token-ttl-seconds: 60"]).decode()
    return subprocess.check_output(["curl", "-s", "-H", "X-aws-ec2-metadata-token: " + tok, "http://169.254.169.254/latest/meta-data/" + path]).decode()


def phase_check_dns(o):
    out("CHECK_DNS %s" % ts())
    host = imds("local-hostname")
    out("mail host private DNS name resolves on this VPC resolver to: %s" % socket.gethostbyname(host))
    ok = set_mail_server(o, host + ":25", attempts=2)
    t0 = ts()
    if ok:
        gen_event(o, "callhome.arw.activity.seen", ["DNS-CHECK-" + ts(), "dnsvol", U(0x21), "dnssvm", U(0xb1)])
        time.sleep(25)
        recs = [r for r in ems(o, t0, show=False) if r["message_name"] == "callhome.arw.activity.seen"]
        for r in recs:
            out("EMS %s seq=%s" % (r["time"], r["seqnum"]))
    out("-- restore the direct IP setting")
    set_mail_server(o, ENV["MAIL_HOST_IP"] + ":25", attempts=2)
    mailbox_dump("after DNS-name check")


def phase_check_tls_relay(o):
    if not ENV.get("RELAY_IP"):
        out("RELAY_IP not set; skipped"); return
    out("CHECK_TLS_RELAY %s" % ts())
    ok = set_mail_server(o, ENV["RELAY_IP"] + ":25", attempts=3)
    t0 = ts()
    if ok:
        gen_event(o, "callhome.arw.activity.seen", ["TLS-RELAY-CHECK-" + ts(), "tlsvol", U(0x31), "tlssvm", U(0xb1)])
        time.sleep(30)
        for r in ems(o, t0, show=False):
            if r["message_name"] == "callhome.arw.activity.seen":
                out("EMS %s seq=%s" % (r["time"], r["seqnum"]))
    out("-- restore the direct IP setting")
    set_mail_server(o, ENV["MAIL_HOST_IP"] + ":25", attempts=2)
    mailbox_dump("after TLS-relay check")


def phase_check_dns_config(o):
    """Cluster DNS is a documented precondition for host names. Configure it on the test cluster, then retry the host name."""
    out("CHECK_DNS_CONFIG %s" % ts())
    host = imds("local-hostname")
    mac = imds("network/interfaces/macs/").split()[0]
    cidr = imds("network/interfaces/macs/%svpc-ipv4-cidr-block" % mac)
    base = [int(x) for x in cidr.split("/")[0].split(".")]
    resolver = "%d.%d.%d.2" % tuple(base[:3])
    code, j = o.call("GET", "network/interface", "lif=fsxadmin&fields=vserver")
    cluster_vs = j["records"][0]["vserver"]
    out("cluster admin vserver: <cluster>; VPC resolver: <vpc-base+2>")
    o.call("GET", "vserver/services/name-service/dns")
    code, j = o.call("POST", "vserver/services/name-service/dns", body={"vserver": cluster_vs, "domains": [host.split(".", 1)[1]], "name_servers": [resolver]})
    out("DNS create http=%s" % code)
    o.call("GET", "vserver/services/name-service/dns")
    ok = set_mail_server(o, host + ":25", attempts=2)
    t0 = ts()
    if ok:
        gen_event(o, "callhome.arw.activity.seen", ["DNS-CONFIG-CHECK-" + ts(), "dnsvol", U(0x22), "dnssvm", U(0xb1)])
        time.sleep(25)
        for r in ems(o, t0, show=False):
            if r["message_name"] == "callhome.arw.activity.seen":
                out("EMS %s seq=%s" % (r["time"], r["seqnum"]))
    out("-- restore the direct IP setting, then remove the DNS setting")
    set_mail_server(o, ENV["MAIL_HOST_IP"] + ":25", attempts=2)
    o.call("DELETE", "vserver/services/name-service/dns", "vserver=%s" % cluster_vs)
    o.call("GET", "vserver/services/name-service/dns")
    mailbox_dump("after DNS-config check")



def cluster_vserver(o):
    code, j = o.call("GET", "network/interface", "lif=fsxadmin&fields=vserver", show=False)
    return j["records"][0]["vserver"]


def other_events(o, since):
    """EMS records that are not ARP: shows mail-delivery side effects if ONTAP logs any."""
    code, j = o.call("GET", "event/log", "severity=*&time=>%s&fields=time,node,seqnum,severity,message-name,event" % since, show=False)
    recs = sorted(j.get("records", []), key=lambda r: r["time"])
    for r in recs:
        if "arw" in r["message_name"]:
            continue
        out("OTHER_EMS %s %s seq=%s %s %s | %s" % (r["time"], r["node"][-3:], r["seqnum"], r["severity"], r["message_name"],
                                                  re.sub(r"\d+\.\d+\.\d+\.\d+", "<ip>", r.get("event", ""))[:160]))
    return recs


def send_probe(o, label, wait=25):
    # event/log "time=>X" excludes events in the same second as X, so look back one second
    t0 = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    gen_event(o, "callhome.arw.activity.seen", ["%s-%s" % (label, t0), "probevol", U(0x60), "probesvm", U(0xb1)], show=False)
    time.sleep(wait)
    recs = [r for r in ems(o, t0, show=False) if r["message_name"] == "callhome.arw.activity.seen"]
    for r in recs:
        out("PROBE %s EMS %s %s seq=%s" % (label, r["time"], r["node"][-3:], r["seqnum"]))
    other_events(o, t0)
    return t0


def phase_diag(o):
    out("DIAG %s" % ts())
    cvs = cluster_vserver(o)
    out("-- management LIF and routes (cluster admin vserver)")
    code, j = o.call("GET", "network/interface", "vserver=%s&fields=lif,address,netmask,home-node,curr-node,curr-port,service-policy,role" % cvs, show=False)
    for r in j.get("records", []):
        out("LIF %s role=%s addr=%s/%s home=%s curr=%s policy=%s" % (r.get("lif"), r.get("role"), r.get("address"), r.get("netmask"),
            (r.get("home_node") or "")[-3:], (r.get("curr_node") or "")[-3:], r.get("service_policy")))
    o.call("GET", "network/route", "vserver=%s&fields=destination,gateway,metric" % cvs)
    out("-- reachability tools as fsxadmin (to the mail host)")
    for path, body in (("network/ping", {"vserver": cvs, "lif": "fsxadmin", "destination": ENV["MAIL_HOST_IP"]}),
                       ("network/ping", {"node": "local", "destination": ENV["MAIL_HOST_IP"]}),
                       ("network/traceroute", {"vserver": cvs, "lif": "fsxadmin", "destination": ENV["MAIL_HOST_IP"]})):
        code, j = o.call("POST", path, body=body, show=False)
        txt = json.dumps(j, ensure_ascii=False)
        out("TOOL %s %s -> HTTP %s %s" % (path, sorted(body.keys()), code, re.sub(r"\d+\.\d+\.\d+\.\d+", "<ip>", txt)[:400]))
    code, j = o.call("POST", "event/notification/destination/check", body={"node": "local", "destination_name": "arp-mail-box"}, show=False)
    out("TOOL event/notification/destination/check -> HTTP %s %s" % (code, json.dumps(j)[:300]))
    out("-- EMS catalog entries that look mail/notification related")
    for pat in ("*mail*", "*smtp*", "ems.*", "*notif*"):
        code, j = o.call("GET", "event/catalog", "message-name=%s&fields=severity" % pat, show=False)
        out("CATALOG %s -> %s" % (pat, [r["message_name"] for r in j.get("records", [])][:20]))


def set_auth(o, user, password=None):
    if user is None:
        code, j = o.call("PATCH", "event/config", body={"mail_server_user": "-"}, show=False)
        out("AUTH user cleared -> HTTP %s" % code)
        return
    code, j = o.call("PATCH", "event/config", body={"mail_server_user": user}, show=False)
    out("AUTH user set -> HTTP %s" % code)
    code, j = o.call("POST", "event/config/set-mail-server-password", body={"password": password}, show=False)  # never logged
    out("AUTH password set -> HTTP %s %s" % (code, "" if code == 200 else json.dumps(j)[:200]))


def phase_auth_tests(o):
    out("AUTH_TESTS %s" % ts())
    ip = ENV["MAIL_HOST_IP"]
    good = open("/root/.imap_pw").read().strip()
    cases = [
        ("A1 port 2525 AUTH-required, correct password", "2525", ("arp-test", good)),
        ("A2 port 2525 AUTH-required, wrong password", "2525", ("arp-test", "wrong-" + good[::-1])),
        ("A3 port 2525 AUTH-required, no AUTH user set", "2525", None),
        ("A4 port 2526 AUTH only after STARTTLS, correct password", "2526", ("arp-test", good)),
    ]
    for label, port, cred in cases:
        out("== %s" % label)
        if cred:
            set_auth(o, *cred)
        else:
            set_auth(o, None)
        ok = set_mail_server(o, "%s:%s" % (ip, port), attempts=2)
        if ok:
            send_probe(o, label.split()[0], wait=30)
        else:
            out("CASE %s: mail_server not accepted" % label.split()[0])
    out("-- restore: no AUTH user, direct IP on 25")
    set_auth(o, None)
    set_mail_server(o, ip + ":25", attempts=2)
    o.call("GET", "event/config")
    history(o, "arp-mail-box")
    mailbox_dump("after auth tests")


def phase_dns_tests(o):
    out("DNS_TESTS %s" % ts())
    cvs = cluster_vserver(o)
    host = imds("local-hostname")
    alias = "arp-mail.test.internal"
    out("-- 1) cluster DNS create (expected 403 as before)")
    mac = imds("network/interfaces/macs/").split()[0]
    cidr = imds("network/interfaces/macs/%svpc-ipv4-cidr-block" % mac)
    b = [int(x) for x in cidr.split("/")[0].split(".")]
    resolver = "%d.%d.%d.2" % (b[0], b[1], b[2])
    code, j = o.call("POST", "vserver/services/name-service/dns", body={"vserver": cvs, "domains": [host.split(".", 1)[1]], "name_servers": [resolver]}, show=False)
    out("CLUSTER_DNS_CREATE -> HTTP %s %s" % (code, json.dumps(j)[:200]))
    out("-- 2) local hosts entry on the cluster admin vserver")
    code, j = o.call("POST", "vserver/services/name-service/dns/hosts", body={"vserver": cvs, "address": ENV["MAIL_HOST_IP"], "hostname": alias}, show=False)
    out("CLUSTER_HOSTS_CREATE -> HTTP %s %s" % (code, json.dumps(j)[:200]))
    o.call("GET", "vserver/services/name-service/dns/hosts", "fields=vserver,address,hostname", show=False)
    ok = set_mail_server(o, alias + ":25", attempts=1)
    out("MAIL_SERVER via hosts entry accepted=%s" % ok)
    if ok:
        send_probe(o, "D2")
    out("-- 3) DNS on the data SVM, then the mail host's VPC DNS name")
    code, j = o.call("POST", "vserver/services/name-service/dns", body={"vserver": SVM, "domains": [host.split(".", 1)[1]], "name_servers": [resolver]}, show=False)
    out("SVM_DNS_CREATE -> HTTP %s %s" % (code, json.dumps(j)[:200]))
    ok = set_mail_server(o, host + ":25", attempts=1)
    out("MAIL_SERVER via data-SVM DNS accepted=%s" % ok)
    if ok:
        send_probe(o, "D3")
    out("-- cleanup")
    set_mail_server(o, ENV["MAIL_HOST_IP"] + ":25", attempts=2)
    o.call("DELETE", "vserver/services/name-service/dns/hosts", "vserver=%s&address=%s" % (cvs, ENV["MAIL_HOST_IP"]), show=False)
    o.call("DELETE", "vserver/services/name-service/dns", "vserver=%s" % SVM, show=False)
    code, j = o.call("GET", "vserver/services/name-service/dns/hosts", "fields=vserver,hostname", show=False)
    out("hosts entries left: %s" % j.get("num_records"))
    mailbox_dump("after DNS tests")


def phase_unreachable(o):
    out("UNREACHABLE %s (Postfix stopped on the mail host while ONTAP keeps the IP setting)" % ts())
    subprocess.run(["systemctl", "stop", "postfix"])
    out("postfix stopped %s" % ts())
    t0 = send_probe(o, "U1", wait=60)
    history(o, "arp-mail-box")
    time.sleep(240)
    out("after 5 min stopped: EMS non-ARP since %s" % t0)
    other_events(o, t0)
    subprocess.run(["systemctl", "start", "postfix"])
    out("postfix started %s ; waiting 10 min for any retry" % ts())
    time.sleep(600)
    other_events(o, t0)
    history(o, "arp-mail-box")
    mailbox_dump("after unreachable test")



def http_listener(port, sink, stop):
    """Plain HTTP receiver on the mail host: records time, source and the Sequence-like fields of each POST."""
    import http.server

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n).decode("utf-8", "replace")
            sink.append((ts(), self.client_address[0], self.path, body))
            self.send_response(200); self.end_headers(); self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("0.0.0.0", port), H)
    srv.timeout = 1
    while not stop.is_set():
        srv.handle_request()
    srv.server_close()


def phase_webhook_tests(o, cases):
    """cases: comma list of internet,internet-fail,http. One notification at a time so one stuck destination cannot hide another."""
    out("WEBHOOK_TESTS %s cases=%s" % (ts(), cases))
    got, stop = [], threading.Event()
    threading.Thread(target=http_listener, args=(8080, got, stop), daemon=True).start()
    time.sleep(1)
    url = ENV.get("WEBHOOK_URL", "").rstrip("/")
    dests = {
        "internet": ("wh-internet", url + "/ems"),
        "internet-fail": ("wh-internet-fail", url + "/ems?fail=1"),
        "http": ("wh-http", "http://%s:8080/ems" % ENV["MAIL_HOST_IP"]),
    }
    waits = {"internet": 90, "internet-fail": 600, "http": 90}
    for case in [c for c in cases.split(",") if c]:
        name, target = dests[case]
        shown = target.replace(url, "<function-url>") if url else target
        shown = re.sub(r"\d+\.\d+\.\d+\.\d+", "<host-ip>", shown)
        code, j = o.call("POST", "event/notification/destination", body={"name": name, "rest_api_url": target}, show=False)
        out("== %s destination create (%s) -> HTTP %s %s" % (case, shown, code, "" if code in (200, 201) else json.dumps(j)[:200]))
        code, j = o.call("POST", "event/notification/destination/check", body={"node": "local", "destination_name": name}, show=False)
        out("   destination check -> HTTP %s %s" % (code, re.sub(r"https?://\S+", "<url>", json.dumps(j))[:260]))
        code, j = o.call("POST", "event/notification", body={"filter_name": "callhome-only", "destinations": [name]}, show=False)
        nid = j.get("ID")
        out("   notification create -> HTTP %s ID=%s" % (code, nid))
        t0 = send_probe(o, "W-" + case, wait=waits[case])
        history(o, name)
        if case == "http":
            out("   HTTP_RECEIVED_AT_HOST=%d" % len(got))
            for g in got:
                seq = re.search(r'"seqnum"\s*:\s*"?(\d+)|sequence-number"?\s*:\s*"?(\d+)|<seqnum>(\d+)', g[3])
                out("   HTTP %s from=%s path=%s seq=%s body_head=%r" % (g[0], re.sub(r"\d+\.\d+\.\d+\.\d+", "<ip>", g[1]), g[2],
                    next((x for x in seq.groups() if x), None) if seq else None, g[3][:160]))
        o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
        o.call("DELETE", "event/notification/destination", "name=%s" % name, show=False)
        out("   %s window %s .. %s" % (case, t0, ts()))
    stop.set()



def phase_webhook_proxy(o, cases="internet"):
    """REST API destination to the internet URL through an HTTP proxy in the file system's subnet (event config -proxy-url)."""
    out("WEBHOOK_PROXY %s" % ts())
    code, j = o.call("PATCH", "event/config", body={"proxy_url": "http://%s:3128" % ENV["MAIL_HOST_IP"]}, show=False)
    out("proxy_url set -> HTTP %s %s" % (code, "" if code == 200 else json.dumps(j)[:200]))
    code, j = o.call("GET", "event/config", "fields=proxy-url", show=False)
    out("event config proxy-url = %s" % re.sub(r"\d+\.\d+\.\d+\.\d+", "<host-ip>", json.dumps(j)))
    try:
        phase_webhook_tests(o, cases)
    finally:
        code, j = o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)
        out("proxy_url cleared -> HTTP %s" % code)
    try:
        log = open("/var/log/squid/access.log").read().splitlines()
        out("SQUID_ACCESS_LINES=%d" % len(log))
        for l in log[-10:]:
            out("  SQUID " + re.sub(r"https?://[^ ]+|[a-z0-9]{20,}\.lambda-url\.[a-z0-9-]+\.on\.aws(:\d+)?", "<function-url>", re.sub(r"\d+\.\d+\.\d+\.\d+", "<ip>", l))[:200])
    except FileNotFoundError:
        out("no squid log")


def phase_check_imap(o):
    out("CHECK_IMAP %s (Dovecot on 127.0.0.1:143, mail client path)" % ts())
    pw = open("/root/.imap_pw").read().strip()
    m = imaplib.IMAP4("127.0.0.1", 143)
    m.login("arp-test", pw)
    typ, data = m.select("INBOX", readonly=True)
    out("INBOX messages: %s" % data[0].decode())
    typ, ids = m.search(None, "ALL")
    for i in ids[0].split():
        typ, d = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (SUBJECT DATE)] BODY.PEEK[TEXT])")
        raw = b" ".join(x[1] for x in d if isinstance(x, tuple)).decode("utf-8", "replace")
        subj = re.search(r"Subject:\s*(.*)", raw)
        seq = re.search(r"Sequence#:\s*(\d+)", raw)
        out("IMAP msg %s subject=%r sequence=%s" % (i.decode(), subj.group(1).strip() if subj else None, seq.group(1) if seq else None))
    m.logout()


def phase_syslog_stall(o):
    """Receivers: UDP 514 logs datagrams; TCP 6514 accepts and never answers (holds the connection)."""
    out("SYSLOG_STALL %s" % ts())
    host = ENV["MAIL_HOST_IP"]
    got = []
    held = []
    stop = threading.Event()

    def udp():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", 514)); s.settimeout(1)
        while not stop.is_set():
            try:
                d, a = s.recvfrom(65535)
                got.append((ts(), d.decode("utf-8", "replace").strip()[:160]))
            except socket.timeout:
                pass

    def tls_hold():
        s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("0.0.0.0", 6514)); s.listen(8); s.settimeout(1)
        while not stop.is_set():
            try:
                c, a = s.accept(); held.append(c)
                out("TLS destination: connection accepted and held open (no TLS answer) at %s" % ts())
            except socket.timeout:
                pass

    threading.Thread(target=udp, daemon=True).start()
    threading.Thread(target=tls_hold, daemon=True).start()
    time.sleep(1)
    o.call("POST", "event/filter", body={"filter_name": "syslog-test"})
    o.call("POST", "event/filter/rule/add", body={"filter_name": "syslog-test", "type": "include", "message_name": "arw.volume.state"})
    o.call("POST", "event/notification/destination", body={"name": "sl-udp", "syslog": host, "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"})
    o.call("POST", "event/notification/destination", body={"name": "sl-tls", "syslog": host, "syslog_transport": "tcp-encrypted", "syslog_message_format": "rfc-5424"})
    o.call("POST", "event/notification", body={"filter_name": "syslog-test", "destinations": ["sl-udp", "sl-tls"]})
    o.call("GET", "event/notification/destination", "type=syslog&fields=name,syslog-port,syslog-transport,syslog-message-format")

    def fire(n):
        gen_event(o, "arw.volume.state", ["enabled", "stall%d" % n, U(0x40 + n), "stallsvm", U(0xb1)], show=False)
        out("EVENT stall%d generated %s" % (n, ts()))

    fire(1); time.sleep(20)
    out("after event 1 (expect UDP delivery; TLS destination holds): udp_received=%d tls_conns_held=%d" % (len(got), len(held)))
    fire(2); time.sleep(60)
    out("after event 2 (stall check): udp_received=%d" % len(got))
    fire(3); time.sleep(300)
    out("after event 3 + 5 min (stall check): udp_received=%d tls_conns_held=%d" % (len(got), len(held)))
    for d in held:
        d.close()
    out("held TLS connections closed %s" % ts()); held.clear()
    time.sleep(60)
    out("1 min after closing the held connection: udp_received=%d" % len(got))
    for g in got:
        out("UDP %s %s" % g)
    for d in ("sl-udp", "sl-tls"):
        history(o, d)
    stop.set()


def phase_syslog_capture(o):
    """The syslog-stall test with packet captures on both sides and the ONTAP configuration and log outputs.

    Receiver side: tcpdump on this host for UDP 514 and TCP 6514. ONTAP side: `debug network tcpdump` on e0e
    (diagnostic privilege through the REST private CLI, `privilege_level=diagnostic`), written to the first test
    volume, which this host mounts over NFS. The volumes come from the template; this phase does not enable ARP.
    Writes syslog_tls_udp.pcap and syslog_stall_ontap.trc under /var/tmp/evidence.
    """
    out("SYSLOG_CAPTURE %s" % ts())
    # a previous run of this phase may have left its objects behind
    c, j = o.call("GET", "event/notification", "fields=ID", show=False)
    for r in j.get("records", []):
        o.call("DELETE", "event/notification", "ID=%s" % r["ID"], show=False)
    for d in ("sl-udp", "sl-tls"):
        o.call("DELETE", "event/notification/destination", "name=%s" % d, show=False)
    o.call("DELETE", "event/filter", "filter-name=syslog-test", show=False)
    subprocess.run(["dnf", "install", "-y", "tcpdump"], capture_output=True)
    vol = VOLS[0]
    code, j = o.call("GET", "network/interface", "vserver=%s&fields=lif,address,service-policy" % SVM, show=False)
    nfs = [r["address"] for r in j.get("records", []) if r.get("service_policy") == "default-data-files"]
    os.makedirs("/mnt/" + vol, exist_ok=True)
    r = subprocess.run(["mount", "-t", "nfs", "-o", "vers=4.1", "%s:/%s" % (nfs[0], vol), "/mnt/" + vol], capture_output=True, text=True)
    out("mount %s rc=%s %s" % (vol, r.returncode, r.stderr.strip()[:100]))
    o.call("PATCH", "volume", "vserver=%s&volume=%s" % (SVM, vol), body={"snapshot_policy": "none"})
    code, j = o.call("GET", "node", "fields=node", show=False)
    nodes = sorted(r["node"] for r in j.get("records", []))
    out("NODES %s" % nodes)
    node = nodes[0]
    pcap = "/var/tmp/evidence/syslog_tls_udp.pcap"
    tcp = subprocess.Popen(["tcpdump", "-i", "any", "-s", "0", "-nn", "-w", pcap, "tcp port 6514 or udp port 514"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out("HOST_TCPDUMP started %s pid=%s" % (ts(), tcp.pid))
    trace = "syslog_stall_ontap.trc"
    code, j = o.call("POST", "debug/network/tcpdump/start", "privilege_level=diagnostic",
                     body={"node": node, "ipspace": "Default", "pass_through": "-i e0e -w /clus/%s/%s/%s" % (SVM, vol, trace)})
    out("ONTAP_TCPDUMP start %s http=%s" % (ts(), code))
    code, j = o.call("GET", "debug/network/tcpdump", "privilege_level=diagnostic")
    t0 = ts()
    time.sleep(3)
    try:
        phase_syslog_stall(o)
    finally:
        out("SYSLOG_STALL_DONE %s" % ts())
        code, j = o.call("POST", "debug/network/tcpdump/stop", "privilege_level=diagnostic", body={"node": node, "ipspace": "Default", "port": "e0e"})
        out("ONTAP_TCPDUMP stop %s http=%s" % (ts(), code))
        time.sleep(3)
        tcp.terminate(); tcp.wait(timeout=10)
        out("HOST_TCPDUMP stopped %s size=%s" % (ts(), os.path.getsize(pcap) if os.path.exists(pcap) else None))
    t1 = ts()
    o.call("GET", "event/notification/destination", "name=sl-*&fields=name,type,syslog,syslog-port,syslog-transport,syslog-message-format")
    o.call("GET", "event/notification", "fields=filter-name,destinations")
    o.call("GET", "event/filter", "filter-name=syslog-test&fields=filter-name,position,type,message-name,severity,snmp-trap-type")
    code, j = o.call("POST", "event/notification/destination/check", "privilege_level=diagnostic", body={"node": node, "destination_name": "sl-tls"})
    code, j = o.call("GET", "event/log", "severity=*&time=>%s&fields=time,node,seqnum,severity,message-name" % t0, show=False)
    recs = sorted(j.get("records", []), key=lambda r: r["time"])
    out("EVENT_LOG %s .. %s records=%d" % (t0, t1, len(recs)))
    for r in recs:
        out("EVENT_LOG %s %s seq=%s %s %s" % (r["time"], r["node"][-3:], r["seqnum"], r["severity"], r["message_name"]))
    for f in glob.glob("/mnt/%s/%s*" % (vol, trace.rsplit(".", 1)[0]))  + glob.glob("/mnt/%s/*.trc" % vol):
        dst = "/var/tmp/evidence/" + os.path.basename(f)
        subprocess.run(["cp", f, dst]); out("COPIED %s size=%s" % (os.path.basename(f), os.path.getsize(dst)))
    subprocess.run(["umount", "/mnt/" + vol], capture_output=True)


def phase_tcpdump_probe(o):
    """Checks that the diagnostic-privilege tcpdump start/stop and `event notification destination check` work."""
    code, j = o.call("GET", "node", "fields=node", show=False)
    node = sorted(r["node"] for r in j.get("records", []))[0]
    o.call("POST", "debug/network/tcpdump/start", "privilege_level=diagnostic", body={"node": node, "ipspace": "Default", "pass_through": "-i e0e -c 10 -w /clus/%s/%s/probe.trc" % (SVM, VOLS[0])})
    o.call("GET", "debug/network/tcpdump", "privilege_level=diagnostic")
    o.call("POST", "debug/network/tcpdump/stop", "privilege_level=diagnostic", body={"node": node, "ipspace": "Default", "port": "e0e"})
    o.call("GET", "event/notification/destination", "name=sl-*&fields=name,type,syslog,syslog-port,syslog-transport,syslog-message-format")
    o.call("POST", "event/notification/destination/check", "privilege_level=diagnostic", body={"node": node, "destination_name": "sl-tls"})


def udp_sink(port, got, stop, label=""):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", port)); s.settimeout(1)
    while not stop.is_set():
        try:
            d, a = s.recvfrom(65535)
            got.append((ts(), a[0], d))
        except socket.timeout:
            pass
    s.close()


def start_sinks(ports):
    got = {p: [] for p in ports}
    stop = threading.Event()
    for p in ports:
        threading.Thread(target=udp_sink, args=(p, got[p], stop), daemon=True).start()
    time.sleep(1)
    return got, stop


def gen_callhome(o, label):
    t0 = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    gen_event(o, "callhome.arw.activity.seen", ["%s-%s" % (label, t0), "probevol", U(0x60), "probesvm", U(0xb1)], show=False)
    out("EVENT %s generated %s" % (label, ts()))
    return t0


def show_sink(got, name, limit=3):
    out("SINK %s received=%d" % (name, len(got)))
    for g in got[:limit]:
        out("  %s from=<ip> %s" % (g[0], re.sub(r"\s+", " ", g[2].decode("utf-8", "replace"))[:200]))


def phase_ems_rest_native(o):
    """Create an EMS filter and a syslog destination through the documented REST API (/api/support/ems/*), then
    send one event through them. Also reads the catalog, system filters and destinations."""
    out("EMS_REST_NATIVE %s" % ts())
    host = ENV["MAIL_HOST_IP"]
    got, stop = start_sinks([514])
    o.call("GET", "NATIVE:support/ems", "fields=*")
    o.call("GET", "NATIVE:support/ems/filters", "fields=name,rules&return_records=true&max_records=20")
    o.call("GET", "NATIVE:support/ems/destinations", "fields=*")
    o.call("GET", "NATIVE:support/ems/messages", "name=callhome.arw.activity.seen&fields=name,severity,snmp_trap_type,deprecated")
    c, j = o.call("POST", "NATIVE:support/ems/filters", body={"name": "rest-callhome", "rules": [
        {"type": "include", "message_criteria": {"name_pattern": "callhome.arw.activity.seen"}}]})
    c, j = o.call("POST", "NATIVE:support/ems/destinations", body={"name": "rest-sl-udp", "type": "syslog", "destination": host,
        "syslog": {"transport": "udp_unencrypted", "format": {"message": "rfc_5424"}}, "filters": [{"name": "rest-callhome"}]})
    o.call("GET", "NATIVE:support/ems/destinations", "name=rest-sl-udp&fields=*")
    gen_callhome(o, "rest-native")
    time.sleep(25)
    show_sink(got[514], "udp514")
    o.call("DELETE", "NATIVE:support/ems/destinations/rest-sl-udp")
    o.call("DELETE", "NATIVE:support/ems/filters/rest-callhome")
    stop.set()


CATALOG_PATTERNS = {
    "capacity": ["monitor.volume.*", "wafl.vol.autoSize.*", "wafl.vol.full*", "*quota*", "*snapshot*reserve*", "vol.*.full*"],
    "ha-failover": ["cf.*", "ha.*", "sfo.*", "*takeover*", "*giveback*"],
    "replication": ["*snapmirror*", "sm.*", "smc.*", "*flexcache*"],
    "security-auth": ["*login*", "*auth*", "*password*", "*passwd*", "secd.*", "mgmt.*"],
    "protocol": ["*cifs*", "*nfs*", "*iscsi*", "*nvme*", "*fpolicy*", "*s3*", "*objstore*"],
    "protection": ["arw.*", "callhome.arw.*", "*snaplock*", "*tamperproof*"],
    "hardware": ["*disk*", "*shelf*", "*fan*", "*psu*", "*nvram*", "*battery*"],
    "system": ["callhome.*", "ems.*", "kern.*", "*health*"],
}


def phase_ems_catalog(o):
    """What the file system's EMS catalog actually contains, per use case (counts, severities, SNMP trap type)."""
    out("EMS_CATALOG %s" % ts())
    c, j = o.call("GET", "version", "fields=version", show=False)
    out("ONTAP_VERSION %s" % json.dumps(j.get("version", j))[:160])
    c, j = o.call("GET", "NATIVE:support/ems/messages", "return_records=false", show=False)
    out("TOTAL_MESSAGES %s" % j.get("num_records"))
    for group, pats in CATALOG_PATTERNS.items():
        seen = {}
        for pat in pats:
            c, j = o.call("GET", "NATIVE:support/ems/messages", "name=%s&fields=name,severity,snmp_trap_type,deprecated&max_records=500" % urllib.parse.quote(pat), show=False)
            for r in j.get("records", []):
                seen[r["name"]] = (r.get("severity"), r.get("snmp_trap_type"), r.get("deprecated"))
        sev = {}
        for n, (s, tt, dep) in seen.items():
            sev[s] = sev.get(s, 0) + 1
        out("GROUP %s patterns=%s distinct=%d by_severity=%s" % (group, pats, len(seen), json.dumps(sev)))
        for n in sorted(seen)[:40]:
            out("   %s %s trap=%s deprecated=%s" % (n, seen[n][0], seen[n][1], seen[n][2]))
    for name in ("default-trap-events", "important-events", "no-info-debug-events"):
        c, j = o.call("GET", "NATIVE:support/ems/filters/%s" % name, "fields=rules", show=False)
        out("SYSTEM_FILTER %s -> http %s rules=%s" % (name, c, json.dumps(j.get("rules"))[:300]))


def phase_ems_snmp(o):
    """SNMP trap destination through the documented REST API: a traphost, an EMS destination of type snmp and a
    filter, then one event; listens on UDP 162 on this host."""
    out("EMS_SNMP %s" % ts())
    host = ENV["MAIL_HOST_IP"]
    got, stop = start_sinks([162])
    o.call("GET", "NATIVE:support/snmp", "fields=*")
    o.call("GET", "NATIVE:support/snmp/traphosts", "fields=*")
    c, j = o.call("POST", "NATIVE:support/snmp/traphosts", body={"host": host})
    o.call("GET", "NATIVE:support/snmp/traphosts", "fields=*")
    o.call("POST", "NATIVE:support/ems/filters", body={"name": "snmp-callhome", "rules": [
        {"type": "include", "message_criteria": {"name_pattern": "callhome.arw.activity.seen"}}]})
    for body in ({"name": "snmp1", "type": "snmp", "filters": [{"name": "snmp-callhome"}]},
                 {"name": "snmp1", "type": "snmp", "destination": "snmp-traphost", "filters": [{"name": "snmp-callhome"}]}):
        c, j = o.call("POST", "NATIVE:support/ems/destinations", body=body)
        if c in (200, 201):
            break
    o.call("GET", "NATIVE:support/ems/destinations", "name=snmp1&fields=*")
    gen_callhome(o, "snmp")
    time.sleep(30)
    show_sink(got[162], "udp162")
    for g in got[162][:2]:
        out("  RAW %s bytes=%d printable=%r" % (g[0], len(g[2]), re.sub(rb"[^\x20-\x7e]", b".", g[2])[:200]))
    o.call("DELETE", "NATIVE:support/ems/destinations/snmp1")
    o.call("DELETE", "NATIVE:support/ems/filters/snmp-callhome")
    o.call("DELETE", "NATIVE:support/snmp/traphosts/%s" % host)
    stop.set()


def phase_ems_hostname(o):
    """Syslog destination given as a host name instead of an IP address (AWS: IP only; NetApp: name or IP)."""
    out("EMS_HOSTNAME %s" % ts())
    ip = ENV["MAIL_HOST_IP"]
    tok = subprocess.run(["curl", "-s", "-X", "PUT", "-H", "X-aws-ec2-metadata-token-ttl-seconds: 60", "http://169.254.169.254/latest/api/token"], capture_output=True, text=True).stdout
    name = subprocess.run(["curl", "-s", "-H", "X-aws-ec2-metadata-token: " + tok, "http://169.254.169.254/latest/meta-data/hostname"], capture_output=True, text=True).stdout.strip()
    out("HOSTNAME_FORM %s" % re.sub(r"[0-9]+", "N", name))
    out("HOSTNAME_USED %s" % ("<private DNS name of the receiver>" if name else name))
    got, stop = start_sinks([514])
    for d in ("hn-udp",):
        c, j = o.call("POST", "event/notification/destination", body={"name": d, "syslog": name, "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}, show=False)
        out("destination create (host name) -> HTTP %s %s" % (c, re.sub(r"ip-[0-9-]+\.[a-z0-9.-]+", "<name>", json.dumps(j))[:200]))
    o.call("POST", "event/filter", body={"filter_name": "hn-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "hn-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    c, j = o.call("POST", "event/notification", body={"filter_name": "hn-f", "destinations": ["hn-udp"]}, show=False)
    out("notification create -> HTTP %s" % c)
    gen_callhome(o, "hostname")
    time.sleep(25)
    show_sink(got[514], "udp514")
    o.call("GET", "event/notification/history", "destination=hn-udp&fields=time,seqnum,message-name")
    for r in o.call("GET", "event/notification", "fields=ID,filter-name,destinations", show=False)[1].get("records", []):
        if r.get("filter_name") == "hn-f":
            o.call("DELETE", "event/notification", "ID=%s" % r["ID"], show=False)
    o.call("DELETE", "event/notification/destination", "name=hn-udp", show=False)
    o.call("DELETE", "event/filter", "filter-name=hn-f", show=False)
    stop.set()


def phase_ems_cwl_syslog(o):
    """Syslog to the CloudWatch Logs syslog ingestion VPC endpoint. ENV VPCE_IP / VPCE_DNS come from run.sh cwl-up."""
    out("EMS_CWL_SYSLOG %s" % ts())
    ip, dns = ENV.get("VPCE_IP", ""), ENV.get("VPCE_DNS", "")
    if not ip:
        raise SystemExit("VPCE_IP not set; run ./run.sh cwl-up first")
    o.call("POST", "event/filter", body={"filter_name": "cwl-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "cwl-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    cases = [("cwl-udp", ip, "udp-unencrypted", None), ("cwl-tcp", ip, "tcp-unencrypted", 1514),
             ("cwl-dns-udp", dns, "udp-unencrypted", None), ("cwl-udp2", ip, "udp-unencrypted", None),
             ("cwl-dns-tcp", dns, "tcp-unencrypted", 1514), ("cwl-dns-tls", dns, "tcp-encrypted", None),
             ("cwl-tls-ip", ip, "tcp-encrypted", None)]
    for name, target, transport, port in cases:
        body = {"name": name, "syslog": target, "syslog_transport": transport, "syslog_message_format": "rfc-5424"}
        if port:
            body["syslog_port"] = port
        c, j = o.call("POST", "event/notification/destination", body=body, show=False)
        shown = json.dumps(j).replace(dns, "<vpce-dns>") if dns else json.dumps(j)
        out("destination create %s (%s, %s) -> HTTP %s %s" % (name, "ip" if target == ip else "dns", transport, c, shown[:160]))
        if c not in (200, 201):
            continue
        c, j = o.call("POST", "event/notification", body={"filter_name": "cwl-f", "destinations": [name]}, show=False)
        nid = j.get("ID")
        t0 = gen_callhome(o, name)
        time.sleep(45)
        history(o, name)
        if nid is not None:
            o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
        out("CASE_END %s %s" % (name, ts()))
    for name, *_ in cases:
        o.call("DELETE", "event/notification/destination", "name=%s" % name, show=False)
    o.call("DELETE", "event/filter", "filter-name=cwl-f", show=False)
    out("CWL_DONE %s" % ts())


def phase_ems_names(o, names):
    """Does each event name exist in this file system's EMS catalog? Prints severity, SNMP trap type and deprecation."""
    out("EMS_NAMES %s" % ts())
    for n in names:
        c, j = o.call("GET", "NATIVE:support/ems/messages", "name=%s&fields=name,severity,snmp_trap_type,deprecated" % urllib.parse.quote(n), show=False)
        recs = j.get("records", [])
        if recs:
            r = recs[0]
            out("NAME %s present severity=%s trap=%s deprecated=%s" % (n, r.get("severity"), r.get("snmp_trap_type"), r.get("deprecated")))
        else:
            out("NAME %s ABSENT (http %s %s)" % (n, c, json.dumps(j.get("error"))[:120]))


def phase_ems_find(o, patterns):
    """List catalog names matching each pattern (severity, trap type, deprecated)."""
    out("EMS_FIND %s" % ts())
    for pat in patterns:
        c, j = o.call("GET", "NATIVE:support/ems/messages", "name=%s&fields=name,severity,deprecated&max_records=300" % urllib.parse.quote(pat), show=False)
        recs = [r for r in j.get("records", []) if not r.get("deprecated")]
        out("FIND %s count=%d" % (pat, len(recs)))
        for r in sorted(recs, key=lambda r: r["name"])[:60]:
            out("   %s %s" % (r["name"], r["severity"]))


def phase_cli_get(o, paths):
    """GET each private-CLI path (read-only) and print the HTTP code and the start of the answer."""
    out("CLI_GET %s" % ts())
    for path in paths:
        path = path.replace("^", "&")   # a literal & would split the SSM shell line
        c, j = o.call("GET", path, show=False)
        out("CLI_GET %s -> HTTP %s %s" % (path, c, json.dumps(j)[:220]))


def phase_role_cmds(o, patterns):
    """Command directories of the fsxadmin role whose name contains any of the patterns (with access level)."""
    out("ROLE_CMDS %s" % ts())
    c, j = o.call("GET", "security/login/role", "role=fsxadmin&fields=cmddirname,access&max_records=1000", show=False)
    recs = j.get("records", [])
    out("ROLE_ENTRIES total=%d" % len(recs))
    for r in recs:
        if any(x in r["cmddirname"] for x in patterns):
            out("ROLE %s %s" % (r["cmddirname"], r.get("access")))


def phase_gen_probe(o, names):
    out("GEN_PROBE %s" % ts())
    for n in names:
        c, j = o.call("POST", "event/generate", body={"message_name": n, "values": []}, show=False)
        out("GEN_PROBE %s -> HTTP %s %s" % (n, c, json.dumps(j.get("error", j))[:260]))


def phase_gen_deliver(o, names):
    """For each catalog event: generate it (placeholder arguments), then check the EMS log and a UDP syslog sink."""
    out("GEN_DELIVER %s" % ts())
    got, stop = start_sinks([514])
    o.call("POST", "event/filter", body={"filter_name": "gen-f"}, show=False)
    for n in names:
        o.call("POST", "event/filter/rule/add", body={"filter_name": "gen-f", "type": "include", "message_name": n}, show=False)
    o.call("POST", "event/notification/destination", body={"name": "gen-udp", "syslog": ENV["MAIL_HOST_IP"], "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}, show=False)
    c, j = o.call("POST", "event/notification", body={"filter_name": "gen-f", "destinations": ["gen-udp"]}, show=False)
    nid = j.get("ID")
    for n in names:
        c, j = o.call("POST", "event/generate", body={"message_name": n, "values": []}, show=False)
        m = re.search(r"requires (\d+) args", json.dumps(j))
        k = int(m.group(1)) if m else 0
        before = len(got[514])
        t0 = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        c, j = o.call("POST", "event/generate", body={"message_name": n, "values": ["gen%d-%s" % (i, ts()) if i == 0 else "1" for i in range(k)]}, show=False)
        time.sleep(4)
        c2, jj = o.call("GET", "event/log", "severity=*&message-name=%s&time=>%s&fields=time,seqnum,severity" % (n, t0), show=False)
        logged = len(jj.get("records", []))
        sev = (jj.get("records") or [{}])[0].get("severity")
        rec = [g for g in got[514][before:] if (" " + n + " ").encode() in g[2]]
        out("GEN %s args=%d generate=HTTP %s %s ems_logged=%d severity=%s udp_received=%d" % (n, k, c, "" if c == 200 else json.dumps(j.get("error", j))[:100], logged, sev, len(rec)))
        for g in rec[:1]:
            out("   %s" % re.sub(r"\s+", " ", g[2].decode("utf-8", "replace"))[:230])
    if nid is not None:
        o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
    o.call("DELETE", "event/notification/destination", "name=gen-udp", show=False)
    o.call("DELETE", "event/filter", "filter-name=gen-f", show=False)
    stop.set()


LABEL_RE = re.compile(r'(mz\d+-[A-Za-z0-9:+-]+)')


def http_sink(port, sink, stop):
    import http.server

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
                parts = []
                while True:
                    size = int(self.rfile.readline().strip().split(b";")[0] or b"0", 16)
                    if size == 0:
                        self.rfile.readline()
                        break
                    parts.append(self.rfile.read(size)); self.rfile.readline()
                raw = b"".join(parts)
            else:
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            sink.append((ts(), self.client_address[0], raw.decode("utf-8", "replace")))
            self.send_response(200); self.end_headers(); self.wfile.write(b"ok")

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("0.0.0.0", port), H)
    srv.timeout = 1
    while not stop.is_set():
        srv.handle_request()
    srv.server_close()


def labels_in(items, idx):
    found = []
    for it in items:
        txt = it[idx].decode("utf-8", "replace") if isinstance(it[idx], bytes) else it[idx]
        m = LABEL_RE.search(txt)
        if m:
            found.append((it[0], m.group(1)))
    return found


def mailbox_labels(tag):
    files = glob.glob("/home/arp-test/Maildir/new/*") + glob.glob("/home/arp-test/Maildir/cur/*")
    for f in sorted(files, key=os.path.getmtime):
        import quopri
        raw = quopri.decodestring(open(f, "rb").read()).decode("utf-8", "replace")
        m = LABEL_RE.search(raw)
        mt = datetime.datetime.fromtimestamp(os.path.getmtime(f), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if m:
            out("%s MAIL %s %s" % (tag, mt, m.group(1)))


def phase_sink(o_unused, seconds):
    """Receivers only (UDP 514, HTTP 8080) for the given seconds; then list what arrived, and the mailbox."""
    out("SINK %s for %ss" % (ts(), seconds))
    udp_got, http_got, stop = [], [], threading.Event()
    threading.Thread(target=udp_sink, args=(514, udp_got, stop), daemon=True).start()
    threading.Thread(target=http_sink, args=(8080, http_got, stop), daemon=True).start()
    time.sleep(int(seconds))
    stop.set()
    for at, lab in labels_in([(g[0], g[2]) for g in udp_got], 1):
        out("SINK UDP %s %s" % (at, lab))
    for at, lab in labels_in([(g[0], g[2]) for g in http_got], 1):
        out("SINK HTTP %s %s" % (at, lab))
    out("SINK totals udp=%d http=%d" % (len(udp_got), len(http_got)))
    for g in udp_got:
        m = re.search(r"gn-[0-9a-z]+-[0-9TZ-]+", g[2].decode("utf-8", "replace"))
        out("SINK UDP_SRC %s %s %s" % (g[0], g[1], m.group(0) if m else "-"))
    try:
        sq = [l for l in open("/var/log/squid/access.log").read().splitlines() if "CONNECT" in l]
        out("SINK SQUID_CONNECT %d" % len(sq))
        for l in sq:
            out("SINK SQUID %s %s" % (datetime.datetime.fromtimestamp(float(l.split()[0]), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), " ".join(l.split()[3:4])))
    except FileNotFoundError:
        out("SINK no squid log")
    mailbox_labels("SINK")


def lif_node(o, cvs):
    c, j = o.call("GET", "network/interface", "vserver=%s&lif=fsxadmin&fields=curr-node,home-node" % cvs, show=False)
    r = (j.get("records") or [{}])[0]
    return (r.get("curr_node") or "?")[-3:]


def phase_maz_dual(o, minutes):
    """Multi-AZ failover: destinations on both subnets, one probe event every 45 s, mail_server switched by node."""
    out("MAZ_DUAL %s minutes=%s" % (ts(), minutes))
    a, c = ENV["MAIL_HOST_IP"], ENV["STANDBY_IP"]
    cvs = cluster_vserver(o)
    udp_got, http_got, stop = [], [], threading.Event()
    threading.Thread(target=udp_sink, args=(514, udp_got, stop), daemon=True).start()
    threading.Thread(target=http_sink, args=(8080, http_got, stop), daemon=True).start()
    time.sleep(1)
    # leftovers from an earlier run of this phase
    c0, j0 = o.call("GET", "event/notification", "fields=ID,filter-name", show=False)
    for r in j0.get("records", []):
        if r.get("filter_name") == "maz-f":
            o.call("DELETE", "event/notification", "ID=%s" % r["ID"], show=False)
    for name in ("sl-a", "sl-c", "rest-a", "rest-c", "mail-a", "wh-proxy"):
        o.call("DELETE", "event/notification/destination", "name=%s" % name, show=False)
    o.call("DELETE", "event/filter", "filter-name=maz-f", show=False)
    o.call("POST", "event/filter", body={"filter_name": "maz-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "maz-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    dests = [("sl-a", {"syslog": a, "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}),
             ("sl-c", {"syslog": c, "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}),
             ("rest-a", {"rest_api_url": "http://%s:8080/ems" % a}),
             ("rest-c", {"rest_api_url": "http://%s:8080/ems" % c}),
             ("mail-a", {"email": "arp-test@arp-test.local"})]
    if ENV.get("WEBHOOK_URL"):
        dests.append(("wh-proxy", {"rest_api_url": ENV["WEBHOOK_URL"].rstrip("/") + "/maz"}))
        code, j = o.call("PATCH", "event/config", body={"proxy_url": "http://%s:3128" % a}, show=False)
        out("PROXY_SET preferred-host http=%s" % code)
    set_mail_server(o, "%s:25" % a)
    nids = {}
    for name, body in dests:
        b = dict(body); b["name"] = name
        code, j = o.call("POST", "event/notification/destination", body=b, show=False)
        out("DEST %s -> HTTP %s %s" % (name, code, "" if code in (200, 201) else json.dumps(j)[:160]))
        code, j = o.call("POST", "event/notification", body={"filter_name": "maz-f", "destinations": [name]}, show=False)
        nids[name] = j.get("ID")
    end = time.time() + int(minutes) * 60
    n, last = 0, lif_node(o, cvs)
    out("LIF_START node=%s %s" % (last, ts()))
    while time.time() < end:
        node = lif_node(o, cvs)
        if node != last:
            out("LIF_CHANGE %s -> %s at %s" % (last, node, ts()))
            target = c if node.endswith("02") else a
            t0 = time.time()
            for attempt in range(1, 9):
                code, j = o.call("PATCH", "event/config", body={"mail_server": "%s:25" % target, "mail_from": "arp-test@arp-test.local"}, show=False)
                if code == 200:
                    break
                out("MAIL_SWITCH_RETRY attempt=%d http=%s %s" % (attempt, code, json.dumps(j)[:140]))
                time.sleep(15)
            out("MAIL_SWITCH to=%s http=%s elapsed=%.1fs %s" % ("standby-host" if target == c else "preferred-host", code, time.time() - t0, "" if code == 200 else json.dumps(j)[:150]))
            if ENV.get("WEBHOOK_URL"):
                t0 = time.time()
                for attempt in range(1, 9):
                    code2, j2 = o.call("PATCH", "event/config", body={"proxy_url": "http://%s:3128" % target}, show=False)
                    if code2 == 200:
                        break
                    out("PROXY_SWITCH_RETRY attempt=%d http=%s %s" % (attempt, code2, json.dumps(j2)[:140]))
                    time.sleep(15)
                out("PROXY_SWITCH to=%s http=%s elapsed=%.1fs %s" % ("standby-host" if target == c else "preferred-host", code2, time.time() - t0, "" if code2 == 200 else json.dumps(j2)[:150]))
            if code == 200:
                time.sleep(15)
            last = node
        n += 1
        label = "mz%d-%s-%s" % (n, node, ts().replace(":", ""))
        gen_event(o, "callhome.arw.activity.seen", [label, "probevol", U(0x60), "probesvm", U(0xb1)], show=False)
        out("PROBE %s node=%s at %s" % (label, node, ts()))
        time.sleep(45)
    out("LOOP_END %s" % ts())
    time.sleep(20)
    for name in nids:
        history(o, name)
    stop.set()
    for at, lab in labels_in([(g[0], g[2]) for g in udp_got], 1):
        out("A UDP %s %s" % (at, lab))
    for at, lab in labels_in([(g[0], g[2]) for g in http_got], 1):
        out("A HTTP %s %s" % (at, lab))
    out("A totals udp=%d http=%d" % (len(udp_got), len(http_got)))
    try:
        sq = [l for l in open("/var/log/squid/access.log").read().splitlines() if "CONNECT" in l]
        out("A SQUID_CONNECT %d" % len(sq))
        for l in sq:
            out("A SQUID %s %s" % (datetime.datetime.fromtimestamp(float(l.split()[0]), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), " ".join(l.split()[3:4])))
    except FileNotFoundError:
        out("A no squid log")
    if http_got:
        out("A HTTP_SAMPLE %r" % re.sub(r"\d+\.\d+\.\d+\.\d+", "<ip>", http_got[0][2])[:700])
    try:
        pl = open("/var/log/postfix.log").read().splitlines()
        bad = [l for l in pl if re.search(r"NOQUEUE|reject|deferred|bounced|warning|fatal", l)]
        out("POSTFIX_ISSUES %d" % len(bad))
        for l in bad[-8:]:
            out("  " + re.sub(r"\d+\.\d+\.\d+\.\d+", "<ip>", l)[:220])
    except FileNotFoundError:
        pass
    mailbox_labels("A")
    c2, j = o.call("GET", "event/log", "severity=*&message-name=callhome.arw.activity.seen&fields=time,node,seqnum,event&max_records=500", show=False)
    for r in sorted(j.get("records", []), key=lambda r: r["time"]):
        m = LABEL_RE.search(r.get("event", ""))
        if m:
            out("EMS %s %s seq=%s %s" % (r["time"], r["node"][-3:], r["seqnum"], m.group(1)))
    for name, nid in nids.items():
        if nid is not None:
            o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
        o.call("DELETE", "event/notification/destination", "name=%s" % name, show=False)
    o.call("DELETE", "event/filter", "filter-name=maz-f", show=False)
    if ENV.get("WEBHOOK_URL"):
        o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)


def phase_ems_reset_probe(o):
    """List and remove every notification and non-system destination, clear proxy_url, then probe UDP and mail to this host."""
    out("RESET_PROBE %s" % ts())
    c, j = o.call("GET", "event/notification", "fields=ID,filter-name,destinations", show=False)
    for r in j.get("records", []):
        out("NOTIF %s %s %s" % (r["ID"], r.get("filter_name"), r.get("destinations")))
        o.call("DELETE", "event/notification", "ID=%s" % r["ID"], show=False)
    c, j = o.call("GET", "event/notification/destination", "fields=name,type", show=False)
    for r in j.get("records", []):
        out("DEST_EXISTING %s %s" % (r["name"], r.get("type")))
        if r["name"] not in ("snmp-traphost",):
            o.call("DELETE", "event/notification/destination", "name=%s" % r["name"], show=False)
    c, j = o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)
    out("PROXY_CLEARED http=%s" % c)
    got, stop = start_sinks([514])
    ok = set_mail_server(o, "%s:25" % ENV["MAIL_HOST_IP"], attempts=2)
    out("MAIL_SERVER_OK %s" % ok)
    o.call("POST", "event/filter", body={"filter_name": "rp-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "rp-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    o.call("POST", "event/notification/destination", body={"name": "rp-udp", "syslog": ENV["MAIL_HOST_IP"], "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}, show=False)
    c, j = o.call("POST", "event/notification", body={"filter_name": "rp-f", "destinations": ["rp-udp"]}, show=False)
    nid = j.get("ID")
    gen_callhome(o, "mz900-reset")
    time.sleep(20)
    out("RESET_UDP received=%d" % len(got[514]))
    o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
    o.call("DELETE", "event/notification/destination", "name=rp-udp", show=False)
    o.call("DELETE", "event/filter", "filter-name=rp-f", show=False)
    stop.set()


def phase_host_capture(o):
    """tcpdump on this host while ONTAP validates mail_server and sends one UDP syslog probe; list LIFs and routes."""
    out("HOST_CAPTURE %s" % ts())
    o.call("GET", "network/interface", "fields=lif,vserver,role,home-node,curr-node,address,status-oper,status-admin,is-home,service-policy")
    o.call("GET", "network/route", "fields=vserver,destination,gateway,metric")
    cap = subprocess.Popen(["tcpdump", "-n", "-i", "any", "-l", "(tcp port 25 or udp port 514) and not host 127.0.0.1"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = []
    threading.Thread(target=lambda: [lines.append(l.rstrip()) for l in cap.stdout], daemon=True).start()
    time.sleep(2)
    got, stop = start_sinks([514])
    set_mail_server(o, "%s:25" % ENV["MAIL_HOST_IP"], attempts=1, settle=2)
    o.call("POST", "event/filter", body={"filter_name": "hc-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "hc-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    o.call("POST", "event/notification/destination", body={"name": "hc-udp", "syslog": ENV["MAIL_HOST_IP"], "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"})
    c, j = o.call("POST", "event/notification", body={"filter_name": "hc-f", "destinations": ["hc-udp"]})
    nid = j.get("ID")
    gen_callhome(o, "hc901")
    time.sleep(25)
    out("HC_UDP received=%d" % len(got[514]))
    history(o, "hc-udp")
    o.call("GET", "event/log", "severity=*&message-name=*notify*|*ems.*|*smtp*|*syslog*&time=>%s&fields=time,node,message-name,event&max_records=40" %
           (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    if nid is not None:
        o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
    o.call("DELETE", "event/notification/destination", "name=hc-udp", show=False)
    o.call("DELETE", "event/filter", "filter-name=hc-f", show=False)
    stop.set()
    cap.terminate()
    time.sleep(1)
    out("TCPDUMP lines=%d" % len(lines))
    for l in lines[:40]:
        out("  " + l[:200])


def phase_gen_node(o):
    """Generate one probe event per node (event generate -node) and see which reaches the UDP sink on this host."""
    out("GEN_NODE %s" % ts())
    got, stop = start_sinks([514])
    o.call("POST", "event/filter", body={"filter_name": "gn-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "gn-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    o.call("POST", "event/notification/destination", body={"name": "gn-udp", "syslog": ENV["MAIL_HOST_IP"], "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}, show=False)
    dnames = ["gn-udp"]
    if ENV.get("STANDBY_IP"):
        o.call("POST", "event/notification/destination", body={"name": "gn-udp-c", "syslog": ENV["STANDBY_IP"], "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}, show=False)
        dnames.append("gn-udp-c")
    c, j = o.call("POST", "event/notification", body={"filter_name": "gn-f", "destinations": dnames}, show=False)
    nid = j.get("ID")
    c, j = o.call("GET", "node", "fields=node", show=False)
    nodes = sorted(r["node"] for r in j.get("records", []))
    for node in nodes + [None]:
        label = "gn-%s-%s" % (node[-2:] if node else "default", ts().replace(":", ""))
        body = {"message_name": "callhome.arw.activity.seen", "values": [label, "probevol", U(0x60), "probesvm", U(0xb1)]}
        if node:
            body["node"] = node
        before = len(got[514])
        o.call("POST", "event/generate", body=body)
        time.sleep(15)
        out("GEN_NODE label=%s requested_node=%s udp_new=%d src=%s" % (label, node[-3:] if node else "default", len(got[514]) - before,
                                                                    ",".join(g[1] for g in got[514][before:])))
    for d in dnames:
        history(o, d)
    if nid is not None:
        o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
    for d in dnames:
        o.call("DELETE", "event/notification/destination", "name=%s" % d, show=False)
    o.call("DELETE", "event/filter", "filter-name=gn-f", show=False)
    stop.set()


def phase_mail_node(o, target):
    """Set mail_server to target, then generate one probe per node to an email destination; history shows the sending node."""
    out("MAIL_NODE %s target=%s" % (ts(), "standby-host" if target == ENV.get("STANDBY_IP") else "preferred-host" if target == ENV["MAIL_HOST_IP"] else target))
    ok = set_mail_server(o, "%s:25" % target, attempts=1, settle=5)
    out("MAIL_NODE set_ok=%s" % ok)
    o.call("GET", "event/config", "fields=mail-server", show=True)
    o.call("POST", "event/filter", body={"filter_name": "mn-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "mn-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    o.call("POST", "event/notification/destination", body={"name": "mn-mail", "email": "arp-test@arp-test.local"}, show=False)
    c, j = o.call("POST", "event/notification", body={"filter_name": "mn-f", "destinations": ["mn-mail"]}, show=False)
    nid = j.get("ID")
    c, j = o.call("GET", "node", "fields=node", show=False)
    for node in sorted(r["node"] for r in j.get("records", [])):
        label = "gn-m%s-%s" % (node[-2:], ts().replace(":", ""))
        o.call("POST", "event/generate", body={"message_name": "callhome.arw.activity.seen", "node": node,
                                               "values": [label, "probevol", U(0x60), "probesvm", U(0xb1)]}, show=False)
        out("MAIL_NODE generated %s on %s" % (label, node[-3:]))
        time.sleep(20)
    history(o, "mn-mail")
    if nid is not None:
        o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
    o.call("DELETE", "event/notification/destination", "name=mn-mail", show=False)
    o.call("DELETE", "event/filter", "filter-name=mn-f", show=False)
    mailbox_labels("MAIL_NODE")


def phase_wh_node(o, proxy_host_key):
    """proxy_url to the host named by the env key; internet webhook; destination check and one probe per node; Squid log."""
    proxy_ip = ENV[proxy_host_key]
    out("WH_NODE %s proxy=%s" % (ts(), proxy_host_key))
    c, j = o.call("PATCH", "event/config", body={"proxy_url": "http://%s:3128" % proxy_ip}, show=False)
    out("PROXY_SET http=%s %s" % (c, "" if c == 200 else json.dumps(j)[:200]))
    url = ENV["WEBHOOK_URL"].rstrip("/") + "/whnode"
    o.call("POST", "event/filter", body={"filter_name": "wn-f"}, show=False)
    o.call("POST", "event/filter/rule/add", body={"filter_name": "wn-f", "type": "include", "message_name": "callhome.arw.activity.seen"}, show=False)
    c, j = o.call("POST", "event/notification/destination", body={"name": "wn-wh", "rest_api_url": url}, show=False)
    out("DEST wn-wh -> HTTP %s" % c)
    c, j = o.call("POST", "event/notification", body={"filter_name": "wn-f", "destinations": ["wn-wh"]}, show=False)
    nid = j.get("ID")
    c, j = o.call("GET", "node", "fields=node", show=False)
    nodes = sorted(r["node"] for r in j.get("records", []))
    for node in nodes:
        c, j = o.call("POST", "event/notification/destination/check", body={"node": node, "destination_name": "wn-wh"}, show=False)
        out("CHECK wn-wh node=%s -> HTTP %s %s" % (node[-3:], c, re.sub(r"https?://\S+", "<url>", json.dumps(j))[:240]))
    for node in nodes:
        label = "gn-w%s-%s" % (node[-2:], ts().replace(":", ""))
        o.call("POST", "event/generate", body={"message_name": "callhome.arw.activity.seen", "node": node,
                                               "values": [label, "probevol", U(0x60), "probesvm", U(0xb1)]}, show=False)
        out("WH_NODE generated %s on %s" % (label, node[-3:]))
        time.sleep(45)
    history(o, "wn-wh")
    if nid is not None:
        o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
    o.call("DELETE", "event/notification/destination", "name=wn-wh", show=False)
    o.call("DELETE", "event/filter", "filter-name=wn-f", show=False)
    c, j = o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)
    out("PROXY_CLEARED http=%s" % c)
    try:
        log = open("/var/log/squid/access.log").read().splitlines()
        for l in log[-6:]:
            p = l.split()
            out("SQUID %s client=%s result=%s method=%s" % (datetime.datetime.fromtimestamp(float(p[0]), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), p[2], p[3], p[5]))
    except (FileNotFoundError, IndexError):
        out("no squid log on this host")


def phase_dest_check(o):
    """event notification destination check from each node to syslog destinations on both hosts."""
    out("DEST_CHECK %s" % ts())
    targets = [("dc-a", ENV["MAIL_HOST_IP"])] + ([("dc-c", ENV["STANDBY_IP"])] if ENV.get("STANDBY_IP") else [])
    for name, ip in targets:
        o.call("POST", "event/notification/destination", body={"name": name, "rest_api_url": "http://%s:8080/check" % ip}, show=False)
    http_got, stop = [], threading.Event()
    threading.Thread(target=http_sink, args=(8080, http_got, stop), daemon=True).start()
    time.sleep(1)
    c, j = o.call("GET", "node", "fields=node", show=False)
    for node in sorted(r["node"] for r in j.get("records", [])):
        for name, ip in targets:
            c, j = o.call("POST", "event/notification/destination/check", body={"node": node, "destination_name": name}, show=False)
            out("CHECK %s node=%s -> HTTP %s %s" % (name, node[-3:], c, re.sub(r"\d+\.\d+\.\d+\.\d+", "<ip>", json.dumps(j))[:240]))
    stop.set()
    out("A HTTP received=%d" % len(http_got))
    for name, ip in targets:
        o.call("DELETE", "event/notification/destination", "name=%s" % name, show=False)


def phase_maz_check(o, minutes):
    """Failover matrix, one row per cycle: management LIF node, the node that runs a command without -node,
    mail_server validation to each host, direct HTTP check from each node to each host (no proxy),
    and the internet webhook check from each node through a proxy on each host."""
    a, c = ENV["MAIL_HOST_IP"], ENV["STANDBY_IP"]
    out("MAZ_CHECK %s minutes=%s" % (ts(), minutes))
    cvs = cluster_vserver(o)
    http_got, stop = [], threading.Event()
    threading.Thread(target=http_sink, args=(8080, http_got, stop), daemon=True).start()
    time.sleep(1)
    o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)
    for name, body in (("mc-a", {"rest_api_url": "http://%s:8080/mc" % a}), ("mc-c", {"rest_api_url": "http://%s:8080/mc" % c}),
                       ("mc-wh", {"rest_api_url": ENV["WEBHOOK_URL"].rstrip("/") + "/mazcheck"})):
        b = dict(body); b["name"] = name
        code, j = o.call("POST", "event/notification/destination", body=b, show=False)
        out("DEST %s -> HTTP %s" % (name, code))
    c0, j = o.call("GET", "node", "fields=node", show=False)
    nodes = sorted(r["node"] for r in j.get("records", []))

    def chk(node, dest):
        cc, jj = o.call("POST", "event/notification/destination/check", body={"node": node, "destination_name": dest}, show=False)
        if cc != 200:
            return "E%s" % cc
        return "ok" if jj.get("check_passed") else "x"

    end, n = time.time() + int(minutes) * 60, 0
    while time.time() < end:
        n += 1
        t0 = time.time()
        lif = lif_node(o, cvs)
        label = "mc%d-%s" % (n, ts().replace(":", ""))
        gen_event(o, "callhome.arw.activity.seen", [label, "probevol", U(0x60), "probesvm", U(0xb1)], show=False)
        time.sleep(2)
        cl, jl = o.call("GET", "event/log", "message-name=callhome.arw.activity.seen&event=*%s*&fields=node" % label, show=False)
        execn = ",".join(r["node"][-2:] for r in jl.get("records", [])) or "?"
        mails = []
        for key, ip in (("A", a), ("C", c)):
            cm, jm = o.call("PATCH", "event/config", body={"mail_server": "%s:25" % ip, "mail_from": "arp-test@arp-test.local"}, show=False)
            mails.append("%s:%s" % (key, "ok" if cm == 200 else ("ring" if "ring" in json.dumps(jm) else "x")))
        o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)
        direct = ["%s>%s:%s" % (nd[-2:], d[-1].upper(), chk(nd, d)) for nd in nodes for d in ("mc-a", "mc-c")]
        prox = []
        for key, ip in (("A", a), ("C", c)):
            cp, jp = o.call("PATCH", "event/config", body={"proxy_url": "http://%s:3128" % ip}, show=False)
            prox += ["%s>WH@%s:%s" % (nd[-2:], key, chk(nd, "mc-wh") if cp == 200 else "setE%s" % cp) for nd in nodes]
        o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)
        out("ROW %s lif=%s exec=%s mail[%s] direct[%s] proxy[%s] (%.0fs)" % (ts(), lif[-2:], execn, " ".join(mails), " ".join(direct), " ".join(prox), time.time() - t0))
        time.sleep(max(5, 60 - (time.time() - t0)))
    stop.set()
    out("A HTTP received=%d" % len(http_got))
    for name in ("mc-a", "mc-c", "mc-wh"):
        o.call("DELETE", "event/notification/destination", "name=%s" % name, show=False)
    o.call("PATCH", "event/config", body={"proxy_url": "-"}, show=False)
    out("MAZ_CHECK_END %s" % ts())


def phase_ems_cleanup(o):
    """Delete leftover notifications, destinations and filters with responses shown; try the documented REST API too; read back."""
    out("CLEANUP %s" % ts())
    o.call("GET", "event/notification", "fields=ID,filter-name,destinations")
    o.call("GET", "event/notification/destination", "fields=name,type,destination")
    o.call("GET", "event/filter", "fields=filter-name")
    c, j = o.call("GET", "event/notification", "fields=ID", show=False)
    for r in j.get("records", []):
        o.call("DELETE", "event/notification", "ID=%s" % r["ID"])
    c, j = o.call("GET", "event/notification", "fields=ID", show=False)
    for r in j.get("records", []):
        o.call("DELETE", "NATIVE:support/ems/notifications/%s" % r["ID"])
    c, j = o.call("GET", "event/notification/destination", "fields=name", show=False)
    for r in j.get("records", []):
        if r["name"] != "snmp-traphost":
            o.call("DELETE", "event/notification/destination", "name=%s" % r["name"])
    c, j = o.call("GET", "NATIVE:support/ems/destinations", "fields=name,type,destination", show=True)
    for r in j.get("records", []):
        if r["name"] != "snmp-traphost" and r.get("type") != "snmp":
            o.call("DELETE", "NATIVE:support/ems/destinations/%s" % urllib.parse.quote(r["name"]))
    c, j = o.call("GET", "event/filter", "fields=filter-name", show=False)
    for r in j.get("records", []):
        if r["filter_name"] in ("maz-f", "rp-f"):
            o.call("DELETE", "event/filter", "filter-name=%s" % r["filter_name"])
    out("== AFTER")
    o.call("GET", "event/notification", "fields=ID,filter-name,destinations")
    o.call("GET", "event/notification/destination", "fields=name,type,destination")
    o.call("GET", "event/config", "fields=mail-server,mail-from,proxy-url")


def _fill(path, mib, chunk=64):
    """Append mib MiB of random data to path; return the MiB written before ENOSPC or the end."""
    import errno

    done = 0
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    try:
        while done < mib:
            n = min(chunk, mib - done)
            try:
                os.write(fd, os.urandom(n * 1024 * 1024))
                os.fsync(fd)
            except OSError as e:
                if e.errno in (errno.ENOSPC, errno.EDQUOT):
                    return done, "errno %s" % errno.errorcode.get(e.errno)
                raise
            done += n
    finally:
        os.close(fd)
    return done, "ok"


def _vol_space(o, name):
    c, j = o.call("GET", "NATIVE:storage/volumes", "name=%s&svm.name=%s&fields=uuid,space.size,space.used,space.available" % (name, SVM), show=False)
    r = (j.get("records") or [{}])[0]
    sp = r.get("space") or {}
    size, used = sp.get("size") or 0, sp.get("used") or 0
    return r.get("uuid"), size, used, (100.0 * used / size if size else 0.0)


def _attack_snapshots(o, volume):
    c, j = o.call("GET", "NATIVE:storage/volumes", "name=%s&svm.name=%s&fields=uuid" % (volume, SVM), show=False)
    vu = (j.get("records") or [{}])[0].get("uuid")
    c, j = o.call("GET", "NATIVE:storage/volumes/%s/snapshots" % vu, "fields=name,uuid,expiry_time,create_time", show=False)
    return vu, [r for r in j.get("records", []) if r["name"].startswith("Anti_ransomware_attack_backup")]


def phase_attack_snapshot_delete(o, volume, clear_first):
    """Delete the attack-time snapshot of a volume through ONTAP REST, with or without clear-suspect first."""
    out("ATTACK_SNAPSHOT_DELETE %s volume=%s clear_first=%s" % (ts(), volume, clear_first))
    vu, snaps = _attack_snapshots(o, volume)
    for s in snaps:
        out("SNAP %s expiry=%s created=%s" % (s["name"], s.get("expiry_time"), s.get("create_time")))
    c, j = o.call("GET", "NATIVE:security/anti-ransomware/suspects", "volume.uuid=%s&fields=*&max_records=3" % vu, show=False)
    out("SUSPECTS before http=%s count=%s" % (c, j.get("num_records")))
    if clear_first == "yes":
        c, j = o.call("POST", "security/anti-ransomware/volume/attack/clear-suspect", body={"vserver": SVM, "volume": volume, "false_positive": True}, show=False)
        out("CLEAR_SUSPECT http=%s" % c)
        time.sleep(30)
        vu, snaps = _attack_snapshots(o, volume)
        for s in snaps:
            out("SNAP after clear %s expiry=%s" % (s["name"], s.get("expiry_time")))
    for s in snaps:
        c, j = o.call("DELETE", "NATIVE:storage/volumes/%s/snapshots/%s" % (vu, s["uuid"]), show=False)
        out("DELETE snapshot %s http=%s %s" % (s["name"], c, "" if c in (200, 202) else json.dumps(j)[:220]))
        if c == 202:
            time.sleep(15)
            job = (j.get("job") or {}).get("uuid")
            c2, jj = o.call("GET", "NATIVE:cluster/jobs/%s" % job, "fields=state,message,code", show=False)
            out("  job state=%s code=%s message=%s" % (jj.get("state"), jj.get("code"), str(jj.get("message"))[:240]))
    vu, left = _attack_snapshots(o, volume)
    out("SNAPSHOTS left %s" % [s["name"] for s in left])


def phase_nearly_full(o):
    """Rewrite the capb volume slowly toward full and list the capacity events ONTAP raises on the way."""
    out("NEARLY_FULL %s" % ts())
    c, j = o.call("GET", "network/interface", "vserver=%s&fields=lif,address,service-policy" % SVM, show=False)
    nfs = [r["address"] for r in j.get("records", []) if r.get("service_policy") == "default-data-files"][0]
    os.makedirs("/mnt/capb", exist_ok=True)
    subprocess.run(["mount", "-t", "nfs", "-o", "vers=4.1", "%s:/%s" % (nfs, "capb"), "/mnt/capb"], capture_output=True)
    if os.path.exists("/mnt/capb/fill.bin"):
        os.remove("/mnt/capb/fill.bin")
    time.sleep(60)
    t0 = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for step, mib in (("1500MiB", 1500), ("+200MiB", 200), ("+100MiB", 100), ("+40MiB", 40), ("+40MiB", 40), ("+40MiB", 40)):
        done, why = _fill("/mnt/capb/fill.bin", mib)
        uuid_b, size_b, used_b, pct_b = _vol_space(o, "capb")
        out("NF %s wrote=%sMiB %s used=%.1f%% at %s" % (step, done, why, pct_b, ts()))
        time.sleep(150)
        c, j = o.call("GET", "event/log", "severity=*&message-name=monitor.volume.*|wafl.vol.full&time=>%s&fields=time,severity,message-name" % t0, show=False)
        out("  EMS so far: %s" % json.dumps(sorted((r["time"][11:19], r["message_name"]) for r in j.get("records", []))))
        if why != "ok":
            break
    subprocess.run(["umount", "/mnt/capb"], capture_output=True)


def phase_real_capacity(o):
    """Fill real volumes (capa: autosize, capb: full, capc: tree quota) and see which EMS events ONTAP raises.

    Volumes capa, capb and capc must exist (2 GiB each, unencrypted, no efficiency) and are mounted here.
    A UDP syslog destination on this host receives a filter on monitor.volume.*, wafl.vol.* and quota.*.
    """
    out("REAL_CAPACITY %s" % ts())
    c, j = o.call("GET", "network/interface", "vserver=%s&fields=lif,address,service-policy" % SVM, show=False)
    nfs = [r["address"] for r in j.get("records", []) if r.get("service_policy") == "default-data-files"][0]
    for v in ("capa", "capb", "capc"):
        os.makedirs("/mnt/" + v, exist_ok=True)
        r = subprocess.run(["mount", "-t", "nfs", "-o", "vers=4.1", "%s:/%s" % (nfs, v), "/mnt/" + v], capture_output=True, text=True)
        out("mount %s rc=%s %s" % (v, r.returncode, r.stderr.strip()[:80]))
    got, stop = start_sinks([514])
    t0 = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    o.call("POST", "event/filter", body={"filter_name": "rc-f"}, show=False)
    for pat in ("monitor.volume.*", "wafl.vol.*", "quota.*", "wafl.quota.*"):
        o.call("POST", "event/filter/rule/add", body={"filter_name": "rc-f", "type": "include", "message_name": pat}, show=False)
    o.call("POST", "event/notification/destination", body={"name": "rc-udp", "syslog": ENV["MAIL_HOST_IP"], "syslog_transport": "udp-unencrypted", "syslog_message_format": "rfc-5424"}, show=False)
    c, j = o.call("POST", "event/notification", body={"filter_name": "rc-f", "destinations": ["rc-udp"]}, show=False)
    nid = j.get("ID")

    # capb: no autosize, fill to full
    uuid_b, size_b, used_b, pct_b = _vol_space(o, "capb")
    out("CAPB start size=%s used=%s pct=%.1f" % (size_b, used_b, pct_b))
    c, j = o.call("PATCH", "NATIVE:storage/volumes/%s" % uuid_b, body={"autosize": {"mode": "off"}}, show=False)
    out("CAPB autosize off http=%s" % c)
    for step, mib in (("to ~85%", 1700), ("to ~96%", 260), ("to full", 400)):
        done, why = _fill("/mnt/capb/fill.bin", mib)
        time.sleep(45)
        u, size_b, used_b, pct_b = _vol_space(o, "capb")
        out("CAPB %s wrote=%sMiB %s used=%.1f%% at %s" % (step, done, why, pct_b, ts()))

    # capa: autosize grow
    uuid_a, size_a, used_a, pct_a = _vol_space(o, "capa")
    out("CAPA start size=%s used=%s" % (size_a, used_a))
    c, j = o.call("PATCH", "NATIVE:storage/volumes/%s" % uuid_a, body={"autosize": {"mode": "grow", "maximum": 4294967296, "grow_threshold": 85}}, show=False)
    out("CAPA autosize grow http=%s %s" % (c, "" if c == 200 else json.dumps(j)[:150]))
    done, why = _fill("/mnt/capa/fill.bin", 1850)
    time.sleep(60)
    u, size_a2, used_a2, pct_a2 = _vol_space(o, "capa")
    out("CAPA wrote=%sMiB %s size %s -> %s used=%.1f%% at %s" % (done, why, size_a, size_a2, pct_a2, ts()))

    # capc: tree quota, soft 100 MiB, hard 200 MiB
    uuid_c, size_c, used_c, pct_c = _vol_space(o, "capc")
    c, j = o.call("POST", "NATIVE:storage/qtrees", body={"svm": {"name": SVM}, "volume": {"name": "capc"}, "name": "q1"}, show=False)
    out("QTREE create http=%s %s" % (c, "" if c in (200, 201) else json.dumps(j)[:150]))
    c, j = o.call("POST", "NATIVE:storage/quota/rules", body={"svm": {"name": SVM}, "volume": {"name": "capc"}, "type": "tree",
                  "qtree": {"name": "q1"}, "space": {"hard_limit": 200 * 1024 * 1024, "soft_limit": 100 * 1024 * 1024}}, show=False)
    out("QUOTA rule http=%s %s" % (c, "" if c in (200, 201) else json.dumps(j)[:150]))
    c, j = o.call("PATCH", "NATIVE:storage/volumes/%s" % uuid_c, body={"quota": {"enabled": True}}, show=False)
    out("QUOTA on http=%s %s" % (c, "" if c in (200, 201, 202) else json.dumps(j)[:150]))
    time.sleep(40)
    os.makedirs("/mnt/capc/q1", exist_ok=True)
    for step, mib in (("150MiB (over soft)", 150), ("100MiB more (over hard)", 100)):
        done, why = _fill("/mnt/capc/q1/fill.bin", mib)
        time.sleep(40)
        out("CAPC %s wrote=%sMiB %s at %s" % (step, done, why, ts()))

    time.sleep(20)
    c, j = o.call("GET", "event/log", "severity=*&message-name=monitor.volume.*|wafl.vol.*|quota.*|wafl.quota.*&time=>%s&fields=time,node,seqnum,severity,message-name" % t0, show=False)
    names = collections.Counter(r["message_name"] for r in j.get("records", []))
    out("EMS_LOGGED since %s: %s" % (t0, json.dumps(dict(names))))
    for r in sorted(j.get("records", []), key=lambda r: r["time"])[:40]:
        out("  EMS %s %s %s" % (r["time"], r["severity"], r["message_name"]))
    udp = collections.Counter()
    for g in got[514]:
        m = re.search(r"\s((?:monitor|wafl|quota)\.[A-Za-z0-9._]+)", g[2].decode("utf-8", "replace"))
        if m:
            udp[m.group(1)] += 1
    out("UDP_RECEIVED: %s" % json.dumps(dict(udp)))
    if nid is not None:
        o.call("DELETE", "event/notification", "ID=%s" % nid, show=False)
    o.call("DELETE", "event/notification/destination", "name=rc-udp", show=False)
    o.call("DELETE", "event/filter", "filter-name=rc-f", show=False)
    stop.set()
    for v in ("capa", "capb", "capc"):
        subprocess.run(["umount", "/mnt/" + v], capture_output=True)


def phase_gen_events(o, count, interval):
    """Raise one placeholder callhome.arw.activity.seen per interval, from this host (not from the poller)."""
    out("GEN_EVENTS %s count=%s interval=%ss" % (ts(), count, interval))
    for i in range(int(count)):
        t0 = time.time()
        gen_callhome(o, "ge%d" % (i + 1))
        time.sleep(max(1, int(interval) - (time.time() - t0)))
    out("GEN_EVENTS_END %s" % ts())


def phase_lif_watch(o, minutes):
    """Print the node that holds the management LIF every 10 seconds, with the HTTP result of the read."""
    out("LIF_WATCH %s minutes=%s" % (ts(), minutes))
    cvs = cluster_vserver(o)
    end = time.time() + int(minutes) * 60
    last = None
    while time.time() < end:
        t0 = time.time()
        code, j = o.call("GET", "network/interface", "vserver=%s&lif=fsxadmin&fields=curr-node" % cvs, show=False)
        node = ((j.get("records") or [{}])[0].get("curr_node") or "?")[-3:] if code == 200 else "http%s" % code
        if node != last:
            out("LIF %s node=%s http=%s" % (ts(), node, code))
            last = node
        time.sleep(max(1, 10 - (time.time() - t0)))
    out("LIF_WATCH_END %s" % ts())


def ssh_cli(o, command, answers):
    """Run one ONTAP CLI command over SSH as fsxadmin, answering password prompts. Returns (exit status, text).

    answers maps a prompt fragment to the text to send; the fsxadmin password is read from the secret
    and sent when "assword:" first appears. Nothing sent is printed.
    """
    import pty
    import select

    raw = subprocess.check_output(["aws", "secretsmanager", "get-secret-value", "--secret-id", ENV["SECRET_ID"],
                                   "--region", ENV["AWS_REGION"], "--query", "SecretString", "--output", "text"])
    admin_pw = json.loads(raw)["password"]
    pid, fd = pty.fork()
    if pid == 0:
        os.execvp("ssh", ["ssh", "-tt", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                          "-o", "LogLevel=ERROR", "fsxadmin@" + ENV["MGMT_DNS"], command])
    buf, sent_admin, used = "", False, set()
    end = time.time() + 90
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 2)
        if not r:
            continue
        try:
            chunk = os.read(fd, 4096).decode("utf-8", "replace")
        except OSError:
            break
        if not chunk:
            break
        buf += chunk
        tail = buf[-300:]
        if not sent_admin and "assword:" in tail:
            os.write(fd, (admin_pw + "\n").encode())
            sent_admin = True
            buf += "\n<admin password sent>\n"
            continue
        for frag, reply in answers.items():
            if frag in tail and frag not in used:
                used.add(frag)
                os.write(fd, (reply + "\n").encode())
                buf += "\n<answer sent for: %s>\n" % frag
    try:
        _, status = os.waitpid(pid, 0)
    except ChildProcessError:
        status = -1
    return status, buf


def phase_ro_role(o, secret_name):
    """Create an ONTAP account that can only read, over SSH, and test what it can do over REST.

    The documented REST endpoints for roles and accounts, and `security login rest-role create` through
    the CLI passthrough, were refused for fsxadmin (HTTP 403). `security login create` is allowed but
    asks for the password interactively, so it is run over SSH. The role is ONTAP's built-in
    `readonly`. The password is generated here and written straight to the named Secrets Manager
    secret as {"username", "password"}; it is never printed.
    """
    import secrets as _secrets

    out("RO_ROLE %s" % ts())
    code, j = o.call("POST", "NATIVE:security/roles", body={"name": "ems_reader", "privileges": [
        {"path": "/api/support/ems/events", "access": "readonly"}]}, show=False)
    out("NATIVE_ROLE_CREATE http=%s" % code)
    code, j = o.call("POST", "security/login/rest-role", body={"role": "ems_reader", "api": "/api/support/ems/events", "access": "readonly"}, show=False)
    out("REST_ROLE_CREATE http=%s" % code)
    pw = _secrets.token_urlsafe(18)
    status, text = ssh_cli(o, "security login create -user-or-group-name emsro -application http "
                              "-authentication-method password -role readonly",
                           {"new password": pw, "Please enter a password": pw, "again": pw, "Retype": pw})
    cleaned = text.replace(pw, "<pw>")
    out("SSH_LOGIN_CREATE status=%s" % status)
    for line in cleaned.splitlines():
        if line.strip():
            out("  ssh> " + line.strip()[:160])
    auth = "Basic " + base64.b64encode(("emsro:" + pw).encode()).decode()

    def call(method, path, body=None):
        req = urllib.request.Request("https://%s/api/%s" % (ENV["MGMT_DNS"], path), method=method,
                                     data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Authorization", auth)
        req.add_header("Content-Type", "application/json")
        try:
            return urllib.request.urlopen(req, context=o.ctx, timeout=60).status
        except urllib.error.HTTPError as e:
            return e.code

    out("RO_GET_EMS_EVENTS http=%s" % call("GET", "support/ems/events?max_records=1&fields=index"))
    out("RO_GET_EMS_EVENTS_FILTERED http=%s" % call("GET", "support/ems/events?message.name=callhome.arw.activity.seen&max_records=2&order_by=index%20desc&fields=index,time,node.name,message.name,message.severity,parameters"))
    out("RO_GET_MESSAGES http=%s" % call("GET", "support/ems/messages?max_records=1&name=callhome.arw.*"))
    out("RO_GET_CLUSTER http=%s" % call("GET", "cluster?fields=name"))
    out("RO_GET_VOLUMES http=%s" % call("GET", "storage/volumes?max_records=1"))
    out("RO_GENERATE http=%s" % call("POST", "private/cli/event/generate",
                                     {"message_name": "callhome.arw.activity.seen", "values": ["x", "v", "u", "s", "u"]}))
    out("RO_PATCH_EVENT_CONFIG http=%s" % call("PATCH", "private/cli/event/config", {"mail_from": "x@example.com"}))
    r = subprocess.run(["aws", "secretsmanager", "put-secret-value", "--region", ENV["AWS_REGION"],
                        "--secret-id", secret_name, "--secret-string",
                        json.dumps({"username": "emsro", "password": pw})],
                       capture_output=True, text=True)
    out("SECRET_WRITE rc=%s" % r.returncode)


def phase_restore_attempt(o):
    out("RESTORE_ATTEMPT %s (original values: mail_server=localhost, mail_from=admin@localhost)" % ts())
    for target in ("localhost", "localhost:25"):
        code, j = o.call("PATCH", "event/config", body={"mail_server": target})
        out("PATCH mail_server=%s -> %s" % (target, code))
    code, j = o.call("PATCH", "event/config", body={"mail_from": "admin@localhost"})
    out("PATCH mail_from=admin@localhost -> %s" % code)
    code, j = o.call("PATCH", "event/config", body={"mail_server": "-"})
    out("PATCH mail_server=- -> %s" % code)
    o.call("GET", "event/config")


def phase_fetch(args):
    f, off, ln = args[0], int(args[1]), int(args[2])
    data = open(f, "rb").read()
    print(base64.b64encode(data).decode()[off:off + ln], end="")


def phase_pack():
    r = subprocess.run("cd /var/tmp && tar czf evidence.tgz evidence && base64 -w0 evidence.tgz > evidence.b64 && wc -c evidence.b64", shell=True, capture_output=True, text=True)
    print(r.stdout)


def main():
    global LOGFILE
    cmd = sys.argv[1]
    if cmd == "fetch":
        phase_fetch(sys.argv[2:]); return
    if cmd == "pack":
        phase_pack(); return
    LOGFILE = "%s/%s.log" % (EVID, cmd)
    if cmd == "sink":
        phase_sink(None, sys.argv[2]); return
    o = Ontap()
    if cmd == "setup": phase_setup(o)
    elif cmd == "p1": phase_p1(o)
    elif cmd == "p2-prepare": phase_p2_prepare(o)
    elif cmd == "p2-run": phase_p2_run(o)
    elif cmd == "p2-observe": phase_p2_observe(o, sys.argv[2])
    elif cmd == "p2-collect": phase_p2_collect(o)
    elif cmd == "check-dns": phase_check_dns(o)
    elif cmd == "check-tls-relay": phase_check_tls_relay(o)
    elif cmd == "check-dns-config": phase_check_dns_config(o)
    elif cmd == "webhook-tests": phase_webhook_tests(o, sys.argv[2] if len(sys.argv) > 2 else "internet,http,internet-fail")
    elif cmd == "webhook-proxy": phase_webhook_proxy(o, sys.argv[2] if len(sys.argv) > 2 else "internet")
    elif cmd == "diag": phase_diag(o)
    elif cmd == "auth-tests": phase_auth_tests(o)
    elif cmd == "dns-tests": phase_dns_tests(o)
    elif cmd == "unreachable": phase_unreachable(o)
    elif cmd == "check-imap": phase_check_imap(o)
    elif cmd == "syslog-stall": phase_syslog_stall(o)
    elif cmd == "restore-attempt": phase_restore_attempt(o)
    elif cmd == "ro-role": phase_ro_role(o, sys.argv[2])
    elif cmd == "lif-watch": phase_lif_watch(o, sys.argv[2])
    elif cmd == "gen-events": phase_gen_events(o, sys.argv[2], sys.argv[3])
    elif cmd == "real-capacity": phase_real_capacity(o)
    elif cmd == "nearly-full": phase_nearly_full(o)
    elif cmd == "attack-snapshot-delete": phase_attack_snapshot_delete(o, sys.argv[2], sys.argv[3])
    elif cmd == "syslog-capture": phase_syslog_capture(o)
    elif cmd == "tcpdump-probe": phase_tcpdump_probe(o)
    elif cmd == "ems-rest-native": phase_ems_rest_native(o)
    elif cmd == "ems-catalog": phase_ems_catalog(o)
    elif cmd == "ems-reset-probe": phase_ems_reset_probe(o)
    elif cmd == "ems-cleanup": phase_ems_cleanup(o)
    elif cmd == "host-capture": phase_host_capture(o)
    elif cmd == "gen-node": phase_gen_node(o)
    elif cmd == "wh-node": phase_wh_node(o, sys.argv[2])
    elif cmd == "dest-check": phase_dest_check(o)
    elif cmd == "maz-check": phase_maz_check(o, sys.argv[2])
    elif cmd == "mail-node": phase_mail_node(o, ENV[sys.argv[2]])
    elif cmd == "maz-dual": phase_maz_dual(o, sys.argv[2])
    elif cmd == "ems-names": phase_ems_names(o, sys.argv[2:])
    elif cmd == "ems-find": phase_ems_find(o, sys.argv[2:])
    elif cmd == "ems-snmp": phase_ems_snmp(o)
    elif cmd == "ems-hostname": phase_ems_hostname(o)
    elif cmd == "ems-cwl-syslog": phase_ems_cwl_syslog(o)
    elif cmd == "gen-probe": phase_gen_probe(o, sys.argv[2:])
    elif cmd == "gen-deliver": phase_gen_deliver(o, sys.argv[2:])
    elif cmd == "cli-get": phase_cli_get(o, sys.argv[2:])
    elif cmd == "role-cmds": phase_role_cmds(o, sys.argv[2:])
    else:
        raise SystemExit("unknown sub-command " + cmd)


if __name__ == "__main__":
    main()
