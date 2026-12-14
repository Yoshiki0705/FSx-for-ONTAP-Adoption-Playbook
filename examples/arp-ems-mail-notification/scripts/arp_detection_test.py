#!/usr/bin/env python3
"""Harmless ARP detection test for an ISOLATED test volume (dummy data only).

Creates dummy text files under <dir>, waits, then encrypts each file with `openssl enc` into a new file with one
never-seen-before extension and deletes the original. This is the same procedure that produced
callhome.arw.activity.seen in our verification (FSx for ONTAP, ONTAP 9.19.1P4D1/P4D3, Single-AZ gen 1).

Run it ONLY on a dedicated test volume mounted over NFS/SMB, with ARP enabled on that volume.
It never touches anything outside <dir>, refuses a non-empty <dir>, and uses no malware.

usage: arp_detection_test.py <empty-dir-on-test-volume> [--files 3000] [--size 4096] [--wait 120] [--ext arpx7] --yes
"""
import argparse, datetime, os, random, subprocess, sys, time


def ts():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gen_files(root, n, size, seed=11):
    random.seed(seed)
    words = "alpha beta gamma delta storage volume report invoice quarterly summary note memo draft client order ledger".split()
    base = " ".join(random.choice(words) for _ in range(2000)).encode()
    for i in range(n):
        d = os.path.join(root, "dir%02d" % (i % 30))
        os.makedirs(d, exist_ok=True)
        off = random.randrange(0, len(base))
        data = base[off:] + base[:off]
        data = (data * (size // len(data) + 1))[:size]
        ext = random.choice(["txt", "csv", "json", "log", "md"])
        with open(os.path.join(d, "doc%05d.%s" % (i, ext)), "wb") as f:
            f.write(data)


def encrypt_all(root, ext):
    count = 0
    for dp, dn, fn in os.walk(root):
        for name in sorted(fn):
            src = os.path.join(dp, name)
            dst = os.path.splitext(src)[0] + "." + ext
            subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-pass", "pass:arp-test-only",
                            "-in", src, "-out", dst], check=True)
            os.remove(src)
            count += 1
    return count


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dir")
    p.add_argument("--files", type=int, default=3000)
    p.add_argument("--size", type=int, default=4096, help="bytes per dummy file")
    p.add_argument("--wait", type=int, default=120, help="seconds between creating and encrypting")
    p.add_argument("--ext", default="arpx7", help="never-seen-before extension for the encrypted files")
    p.add_argument("--yes", action="store_true", help="confirm that <dir> is on an isolated test volume")
    a = p.parse_args()
    if not a.yes:
        sys.exit("refusing to run without --yes (use an isolated test volume only)")
    if not 1 <= a.files <= 10000:
        sys.exit("--files must be between 1 and 10000")
    os.makedirs(a.dir, exist_ok=True)
    if os.listdir(a.dir):
        sys.exit("refusing: %s is not empty" % a.dir)
    print("GEN_START %s files=%d size=%d dir=%s" % (ts(), a.files, a.size, a.dir), flush=True)
    gen_files(a.dir, a.files, a.size)
    os.sync()
    print("GEN_END %s" % ts(), flush=True)
    time.sleep(a.wait)
    print("ENCRYPT_START %s ext=.%s" % (ts(), a.ext), flush=True)
    n = encrypt_all(a.dir, a.ext)
    os.sync()
    print("ENCRYPT_END %s encrypted=%d" % (ts(), n), flush=True)
    print("Now watch: event log show -message-name callhome.arw.activity.seen ; "
          "security anti-ransomware volume show -vserver <svm> -volume <vol>  (allow 40+ minutes)", flush=True)


if __name__ == "__main__":
    main()
