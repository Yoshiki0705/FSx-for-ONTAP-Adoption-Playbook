"""smb_s3_read harness (run as s3ab2.py on 2026-12-28): one process, one clock, four read targets (SMB / S3 Access Points / S3 Standard / S3 Standard-IA).
Method follows the S3-Burst-on-ONTAP-Files harness: retries disabled, connection pool = concurrency,
nearest-rank percentiles (computed offline). SMB reads use CreateFileW + FILE_FLAG_NO_BUFFERING.
Run-id s3ab2-20261228 (SVM-B; targets SMB / AP / STD; STD is a same-day subset: conc 1 and 32, first read). Password for the SMB identity comes from env S3AB_PW (never written to disk)."""
import os, sys, time, json, ctypes, ctypes.wintypes as wt, threading, hashlib, gzip, argparse, mmap, random, io
from concurrent.futures import ThreadPoolExecutor
import boto3
from botocore.config import Config

CFG = json.load(open(r'C:\s3ab\config.json'))
REGION = 'ap-northeast-1'
if 'S3AB_PW' not in os.environ:
    os.environ['S3AB_PW'] = boto3.client('ssm', region_name=REGION).get_parameter(
        Name='/s3ab2/20261228/reader', WithDecryption=True)['Parameter']['Value']
BUCKET = CFG['bucket']; AP = CFG['ap_arn']; UNC = CFG['unc']
RAW = r'C:\s3ab\raw'
SIZES = {'8k': 8192, '64k': 65536, '1m': 1048576}
CONCS = [1, 4, 32, 80]
NW = 1000          # reads per W cell
CORP = 12000       # W objects per size per target
NR = 20            # R files
RSIZE = 1 << 30
VOL = True
TARGETS = ['SMB', 'AP', 'STD']
STD_N = 6000       # STD objects per size (conc 1 and 32 only: 2 conc x 3 reps x 1000)

# ---------------------------------------------------------------- Windows
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
adv = ctypes.WinDLL('advapi32', use_last_error=True)
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID, wt.DWORD, wt.DWORD, wt.HANDLE]
k32.CreateFileW.restype = wt.HANDLE
k32.ReadFile.argtypes = [wt.HANDLE, wt.LPVOID, wt.DWORD, ctypes.POINTER(wt.DWORD), wt.LPVOID]
k32.ReadFile.restype = wt.BOOL
k32.CloseHandle.argtypes = [wt.HANDLE]
INVALID = wt.HANDLE(-1).value
_ReadFile = k32.ReadFile
GENERIC_READ = 0x80000000; FILE_SHARE_READ = 1; OPEN_EXISTING = 3; NO_BUF = 0x20000000


class OVERLAPPED(ctypes.Structure):
    _fields_ = [('Internal', ctypes.c_size_t), ('InternalHigh', ctypes.c_size_t),
                ('Offset', wt.DWORD), ('OffsetHigh', wt.DWORD), ('hEvent', wt.HANDLE)]


_tok = None
def token():
    """Network-only logon (type 9): outbound SMB authenticates as s3ab_reader; no local logon right needed."""
    global _tok
    if _tok is None:
        t = wt.HANDLE()
        ok = adv.LogonUserW(CFG['user'], CFG['domain'], os.environ['S3AB_PW'], 9, 3, ctypes.byref(t))
        if not ok:
            raise OSError('LogonUser failed %d' % ctypes.get_last_error())
        _tok = t
    return _tok

def impersonate():
    if not adv.ImpersonateLoggedOnUser(token()):
        raise OSError('Impersonate failed %d' % ctypes.get_last_error())

_tl = threading.local()
def tbuf():
    b = getattr(_tl, 'buf', None)
    if b is None:
        mm = mmap.mmap(-1, 1 << 20)
        _tl.mm = mm
        _tl.buf = ctypes.addressof(ctypes.c_char.from_buffer(mm))
    return _tl.buf

def smb_path(rel):
    return UNC + '\\' + rel.replace('/', '\\')

def smb_read_file(rel, size):
    """open + one full read + close. returns (open_ms, total_ms, err)."""
    p = smb_path(rel)
    buf = tbuf()
    t0 = time.perf_counter()
    h = k32.CreateFileW(p, GENERIC_READ, FILE_SHARE_READ, None, OPEN_EXISTING, NO_BUF, None)
    t1 = time.perf_counter()
    if h == INVALID or h is None:
        return (t1 - t0) * 1e3, (t1 - t0) * 1e3, 'open%d' % ctypes.get_last_error()
    n = wt.DWORD(0)
    ok = k32.ReadFile(h, buf, size, ctypes.byref(n), None)
    err = '' if ok and n.value == size else 'read%d_%d' % (ctypes.get_last_error(), n.value)
    k32.CloseHandle(h)
    t2 = time.perf_counter()
    return (t1 - t0) * 1e3, (t2 - t0) * 1e3, err

def smb_open_keep(rel):
    h = k32.CreateFileW(smb_path(rel), GENERIC_READ, FILE_SHARE_READ, None, OPEN_EXISTING, NO_BUF, None)
    if h == INVALID or h is None:
        raise OSError('open %s failed %d' % (rel, ctypes.get_last_error()))
    return h

def smb_read_at(h, off, size):
    """one positioned read. Per-thread OVERLAPPED / byte-count objects are reused (fewer allocations per read)."""
    st = getattr(_tl, 'st', None)
    if st is None:
        ov = OVERLAPPED(); n = wt.DWORD(0)
        st = _tl.st = (ov, n, ctypes.byref(ov), ctypes.byref(n), tbuf())
    ov, n, ovr, nr_, buf = st
    ov.Offset = off & 0xFFFFFFFF; ov.OffsetHigh = off >> 32
    t0 = time.perf_counter()
    ok = _ReadFile(h, buf, size, nr_, ovr)
    t1 = time.perf_counter()
    if ok and n.value == size:
        return (t1 - t0) * 1e3, ''
    return (t1 - t0) * 1e3, 'read%d_%d' % (ctypes.get_last_error(), n.value)
# ---------------------------------------------------------------- S3
def s3client(conc):
    return boto3.session.Session().client('s3', region_name=REGION, config=Config(
        retries={'max_attempts': 1, 'mode': 'standard'}, max_pool_connections=max(conc, 10),
        connect_timeout=5, read_timeout=60, signature_version='s3v4'))

def s3loc(target, rel):
    """rel like 'w/8k/d0/000000.bin' -> (Bucket, Key)"""
    if target == 'AP': return AP, rel
    if target == 'STD': return BUCKET, 'std/' + rel
    if target == 'IA': return BUCKET, 'ia/' + rel
    raise ValueError(target)

def s3_get(c, target, rel, rng=None):
    b, k = s3loc(target, rel)
    kw = {'Bucket': b, 'Key': k}
    if rng: kw['Range'] = 'bytes=%d-%d' % rng
    t0 = time.perf_counter()
    try:
        r = c.get_object(**kw)
        t1 = time.perf_counter()
        body = r['Body'].read()
        t2 = time.perf_counter()
        return body, (t1 - t0) * 1e3, (t2 - t0) * 1e3, ''
    except Exception as e:
        t2 = time.perf_counter()
        code = getattr(e, 'response', {}).get('Error', {}).get('Code', type(e).__name__)
        return b'', (t2 - t0) * 1e3, (t2 - t0) * 1e3, str(code)[:40]

def relw(size_label, idx):
    return 'w/%s/d%d/%06d.bin' % (size_label, idx // 3000, idx)

def relv(size_label, i):
    return 'v/%s/%03d.bin' % (size_label, i)

def relr(j):
    return 'r/u%03d.bin' % j

# ---------------------------------------------------------------- R pattern
_B = None
def rblock():
    global _B
    if _B is None:
        rnd = random.Random(20261228)
        _B = rnd.randbytes(64 << 20)
    return _B

def rbytes(j, off, n):
    """content of R file j at [off, off+n): the 64 MiB block rotated by j*4096, repeated."""
    B = rblock(); L = len(B); out = bytearray()
    pos = (off + j * 4096) % L
    while n > 0:
        take = min(n, L - pos)
        out += B[pos:pos + take]; n -= take; pos = 0
    return bytes(out)

class RFile(io.RawIOBase):
    def __init__(self, j): self.j = j; self.pos = 0
    def readable(self): return True
    def read(self, n=-1):
        if n is None or n < 0: n = RSIZE - self.pos
        n = min(n, RSIZE - self.pos)
        if n <= 0: return b''
        d = rbytes(self.j, self.pos, n); self.pos += n; return d
    def readinto(self, b):
        d = self.read(len(b)); b[:len(d)] = d; return len(d)

# ---------------------------------------------------------------- sampler
class Sampler(threading.Thread):
    def __init__(self, path):
        super().__init__(daemon=True); self.path = path; self.stop = False
    def run(self):
        import psutil
        psutil.cpu_percent(None); n0 = psutil.net_io_counters()
        with open(self.path, 'a') as f:
            while not self.stop:
                time.sleep(5)
                n = psutil.net_io_counters()
                f.write('%.1f,%.1f,%d,%d\n' % (time.time(), psutil.cpu_percent(None), n.bytes_recv - n0.bytes_recv, n.bytes_sent - n0.bytes_sent))
                f.flush(); n0 = n

# ---------------------------------------------------------------- gen / verify
def sha(b): return hashlib.sha256(b).hexdigest()

def cmd_gen(a):
    os.makedirs(RAW, exist_ok=True)
    man = open(os.path.join(RAW, 'manifest.jsonl'), 'a')
    mlock = threading.Lock()
    c = s3client(32)
    def put(target, rel, data):
        b, k = s3loc(target, rel)
        kw = {'Bucket': b, 'Key': k, 'Body': data}
        c.put_object(**kw)
    def smbwrite(rel, data):
        # Files on the volume are written through the S3 Access Point (PutObject, as s3ab_reader) and read back
        # over SMB and over the Access Point. Same bytes, same files.
        put('AP', rel, data)
    def one(job):
        kind, lab, i = job
        size = SIZES[lab]
        data = os.urandom(size)
        h = sha(data)
        if kind == 'w':
            if VOL: smbwrite(relw(lab, i), data); smbwrite(relw(lab, CORP + i), data)
            if i < STD_N: put('STD', relw(lab, i), data)
            with mlock: man.write(json.dumps({'k': 'w', 'size': lab, 'i': i, 'sha': h}) + '\n')
        elif kind == 'v':
            if VOL: smbwrite(relv(lab, i), data)
            put('STD', relv(lab, i), data)
            with mlock: man.write(json.dumps({'k': 'v', 'size': lab, 'i': i, 'sha': h}) + '\n')
        elif kind == 'k':
            for rel in ('warm/known.bin',):
                if VOL: smbwrite(rel, data)
                put('STD', rel, data)
            with mlock: man.write(json.dumps({'k': 'k', 'size': lab, 'i': 0, 'sha': h}) + '\n')
    jobs = [('k', '8k', 0)]
    jobs += [('v', lab, i) for lab in SIZES for i in range(200)]
    if a.part in ('all', 'w'):
        jobs += [('w', lab, i) for lab in SIZES for i in range(CORP)]
    if a.part == 'smoke':
        jobs = [('k', '8k', 0)]
    t0 = time.time()
    with ThreadPoolExecutor(32) as ex:
        for n, _ in enumerate(ex.map(one, jobs)):
            if n % 2000 == 0: print('gen', n, len(jobs), round(time.time() - t0), flush=True)
    man.flush()
    if a.part == 'smoke':
        print('SMOKE', control('SMB', None), control('AP', c), control('STD', c)); return
    if a.part in ('all', 'r'):
        # R: files on the volume (shared by SMB and AP). 20 x 1 GiB. No STD copy (STD is W-only, subset).
        from boto3.s3.transfer import TransferConfig
        tc = TransferConfig(multipart_threshold=64 << 20, multipart_chunksize=64 << 20, max_concurrency=8)
        def rsmb(j):
            c.upload_fileobj(RFile(j + 1), AP, relr(j + 1), Config=tc)
            return j
        def rs3(args):
            j, target = args
            b, k = s3loc(target, relr(j + 1))
            extra = {'StorageClass': 'STANDARD_IA'} if target == 'IA' else {}
            c.upload_fileobj(RFile(j + 1), b, k, Config=tc, ExtraArgs=extra)
            return j
        if VOL:
            with ThreadPoolExecutor(4) as ex: list(ex.map(rsmb, range(NR)))
        print('R smb done', round(time.time() - t0), flush=True)
    print('GEN DONE', round(time.time() - t0), flush=True)


def cmd_verify(a):
    man = {}
    for line in open(os.path.join(RAW, 'manifest.jsonl')):
        d = json.loads(line); man[(d['k'], d['size'], d['i'])] = d['sha']
    res = {}
    def readfull(target, rel, size, c):
        if target == 'SMB':
            p = smb_path(rel)
            with open(p, 'rb') as f: return f.read()
        body, _, _, err = s3_get(c, target, rel)
        return body if not err else b'ERR' + err.encode()
    c = s3client(16)
    for target in TARGETS:
        ok = bad = 0
        def chk(job):
            lab, i = job
            if target in ('SMB',): impersonate()
            d = readfull(target, relv(lab, i), SIZES[lab], c)
            return sha(d) == man[('v', lab, i)]
        jobs = [(lab, i) for lab in SIZES for i in range(200)]
        with ThreadPoolExecutor(16, initializer=(impersonate if target == 'SMB' else None)) as ex:
            for r in ex.map(chk, jobs):
                if r: ok += 1
                else: bad += 1
        # R spot check: 30 ranges of 64 KiB
        rnd = random.Random(7); rok = rbad = 0
        for _ in range(0 if target == 'STD' else 30):
            j = rnd.randint(1, NR); off = rnd.randrange(0, RSIZE, 65536)
            if target == 'SMB':
                impersonate()
                with open(smb_path(relr(j)), 'rb') as f: f.seek(off); d = f.read(65536)
            else:
                d, _, _, err = s3_get(c, target, relr(j), (off, off + 65535))
            if d == rbytes(j, off, 65536): rok += 1
            else: rbad += 1
        res[target] = {'v_ok': ok, 'v_bad': bad, 'r_ok': rok, 'r_bad': rbad}
        print(target, res[target], flush=True)
    json.dump(res, open(os.path.join(RAW, 'verify.json'), 'w'))

# ---------------------------------------------------------------- run
ORDERS = {1: ['SMB', 'STD', 'AP'], 2: ['AP', 'SMB', 'STD'], 3: ['SMB', 'STD', 'AP']}

def control(target, c):
    """known-good read through the same path; (ok, ms)"""
    rel = 'warm/known.bin'
    if target == 'SMB':
        impersonate(); _, ms, err = smb_read_file(rel, 8192); return err == '', ms
    body, _, ms, err = s3_get(c, target, rel)
    return (err == '' and len(body) == 8192), ms

def prewarm(target, c, conc):
    if target == 'SMB': return
    b, _ = s3loc(target, '')
    pre = {'AP': 'warm/', 'STD': 'std/warm/'}[target]
    def lst(_):
        c.list_objects_v2(Bucket=b, Prefix=pre, MaxKeys=1)
    with ThreadPoolExecutor(conc) as ex: list(ex.map(lst, range(conc * 2)))

def w_cell(target, c, lab, conc, base, rows, cid, pas):
    size = SIZES[lab]
    items = list(range(base, base + NW))
    def work(i):
        if target == 'SMB':
            o, tot, err = smb_read_file(relw(lab, i), size); return (i, o, tot, size if not err else 0, err)
        body, f, tot, err = s3_get(c, target, relw(lab, i))
        if not err and len(body) != size: err = 'short%d' % len(body)
        return (i, f, tot, len(body), err)
    t0 = time.perf_counter(); e0 = time.time()
    # t_rel needs per-read start; wrap
    def timed(i):
        s = time.perf_counter() - t0
        r = work(i)
        return (cid, pas) + r[:1] + (round(s * 1e3, 3),) + r[1:]
    with ThreadPoolExecutor(conc, initializer=(impersonate if target == 'SMB' else None)) as ex:
        out = list(ex.map(timed, items))
    wall = time.perf_counter() - t0
    rows.extend(out)
    return e0, e0 + wall, wall, out

def r_cell(target, c, lab, conc, nreads, seed, rows, cid, files=None, seconds=None, warm=0):
    size = SIZES[lab]
    rnd = random.Random(seed)
    fl = files or list(range(1, NR + 1))
    nslots = RSIZE // size
    plan = [(rnd.choice(fl), rnd.randrange(nslots) * size) for _ in range(nreads)]
    tl = threading.local()
    def init():
        if target == 'SMB':
            impersonate(); tl.h = {j: smb_open_keep(relr(j)) for j in fl}
    t0 = time.perf_counter(); e0 = time.time()
    def work(k):
        j, off = plan[k % len(plan)]
        s = time.perf_counter() - t0
        if seconds and s > seconds: return None
        if target == 'SMB':
            ms, err = smb_read_at(tl.h[j], off, size); f = ms
        else:
            body, f, ms, err = s3_get(c, target, relr(j), (off, off + size - 1))
            if not err and len(body) != size: err = 'short%d' % len(body)
        return (cid, 1, k, round(s * 1e3, 3), f, ms, size if not err else 0, err)
    n = nreads if not seconds else 10 ** 7
    with ThreadPoolExecutor(conc, initializer=init) as ex:
        out = [r for r in ex.map(work, range(n)) if r is not None] if not seconds else \
              [r for r in _drain(ex, work, seconds) if r is not None]
    wall = time.perf_counter() - t0
    rows.extend(out)
    return e0, e0 + wall, wall, out

def _drain(ex, work, seconds):
    # time-bounded: keep every worker busy until the deadline
    import itertools
    cnt = itertools.count()
    lock = threading.Lock()
    res = []
    def loop():
        loc = []
        while True:
            with lock: k = next(cnt)
            r = work(k)
            if r is None: break
            loc.append(r)
        return loc
    futs = [ex.submit(loop) for _ in range(ex._max_workers)]
    for f in futs: res.extend(f.result())
    return res

def write_block(path, rows, header):
    with gzip.open(path, 'wt', newline='') as f:
        f.write(','.join(header) + '\n')
        for r in rows: f.write(','.join(str(x) for x in r) + '\n')

def cmd_run(a):
    os.makedirs(RAW, exist_ok=True)
    samp = Sampler(os.path.join(RAW, 'sys.csv')); samp.start()
    cells = open(os.path.join(RAW, 'cells.jsonl'), 'a')
    reps = [int(x) for x in a.reps.split(',')]
    concs = [int(x) for x in a.concs.split(',')]
    passes = [int(x) for x in a.passes.split(',')]
    for rep in reps:
        for target in ORDERS[rep]:
            if a.only and target not in a.only.split(','): continue
            out = os.path.join(RAW, '%s_r%d_%s.csv.gz' % (a.track, rep, target))
            if os.path.exists(out): print('skip', out); continue
            c = s3client(80) if target != 'SMB' else None
            rows = []; bstart = time.time()
            print('BLOCK', a.track, rep, target, time.strftime('%H:%M:%S', time.gmtime()), flush=True)
            ok, ms = control(target, c)
            if not ok:
                time.sleep(10); ok, ms = control(target, c)
            cells.write(json.dumps({'ev': 'block_start', 'track': a.track, 'rep': rep, 'target': target, 't': bstart, 'control_ok': ok, 'control_ms': ms}) + '\n')
            if a.track == 'W':
                for pas in passes:
                    for lab in SIZES:
                        for ci, conc in enumerate(concs):
                            base = (ci * 3 + rep - 1) * NW + (CORP if target == 'AP' else 0)
                            cid = '%s-%s-c%d-r%d' % (target, lab, conc, rep)
                            if pas == 1:
                                prewarm(target, c, conc)
                            ok, _ = control(target, c)
                            e0, e1, wall, out = w_cell(target, c, lab, conc, base, rows, cid, pas)
                            errs = sum(1 for r in out if r[-1])
                            cells.write(json.dumps({'ev': 'cell', 'track': 'W', 'cell': cid, 'pass': pas, 'target': target, 'size': lab,
                                                    'conc': conc, 'rep': rep, 't0': e0, 't1': e1, 'wall': wall, 'n': len(out), 'errs': errs,
                                                    'control_ok': ok}) + '\n'); cells.flush()
                write_block(os.path.join(RAW, '%s_r%d_%s.csv.gz' % (a.track, rep, target)), rows,
                            ['cell', 'pass', 'idx', 't_rel_ms', 'first_ms', 'total_ms', 'bytes', 'err'])
            else:
                cfgs = [(lab, 32, 2000, 'r%d' % rep) for lab in SIZES]
                if rep == 1: cfgs += [(lab, 1, 500, 'r1') for lab in SIZES]
                for lab, conc, n, tag in cfgs:
                    cid = '%s-%s-c%d-%s' % (target, lab, conc, tag)
                    seed = hash_seed(lab, conc, rep)
                    prewarm(target, c, conc)
                    ok, _ = control(target, c)
                    e0, e1, wall, out = r_cell(target, c, lab, conc, n, seed, rows, cid)
                    errs = sum(1 for r in out if r[-1])
                    cells.write(json.dumps({'ev': 'cell', 'track': 'R', 'cell': cid, 'pass': 1, 'target': target, 'size': lab,
                                            'conc': conc, 'rep': rep, 't0': e0, 't1': e1, 'wall': wall, 'n': len(out), 'errs': errs,
                                            'control_ok': ok}) + '\n'); cells.flush()
                write_block(os.path.join(RAW, '%s_r%d_%s.csv.gz' % (a.track, rep, target)), rows,
                            ['cell', 'pass', 'k', 't_rel_ms', 'first_ms', 'total_ms', 'bytes', 'err'])
            cells.write(json.dumps({'ev': 'block_end', 'track': a.track, 'rep': rep, 'target': target, 't': time.time()}) + '\n'); cells.flush()
            print('BLOCK DONE', a.track, rep, target, round(time.time() - bstart), flush=True)
    samp.stop = True
    print('RUN DONE', flush=True)

def hash_seed(lab, conc, rep):
    return int(hashlib.sha256(('%s-%d-%d' % (lab, conc, rep)).encode()).hexdigest()[:8], 16)

def cmd_c1(a):
    """control C1: harness R-SMB 8 KiB conc 32 on ONE file, time-bounded, first --warm seconds discarded."""
    rows = []
    impersonate()
    samp = Sampler(os.path.join(RAW, 'sys_c1_%s.csv' % a.tag)); samp.start()
    e0, e1, wall, out = r_cell('SMB', None, '8k', 32, 1000, 99, rows, 'C1', files=[1], seconds=a.seconds)
    keep = [r for r in out if r[3] >= a.warm * 1000]
    dur = a.seconds - a.warm
    lat = sorted(r[5] for r in keep if not r[7])
    res = {'reads_total': len(out), 'reads_kept': len(keep), 'errs': sum(1 for r in keep if r[7]), 'seconds_kept': dur,
           'iops': len(keep) / dur, 'p50_ms': lat[int(0.5 * len(lat))] if lat else None, 't0': e0, 't1': e1}
    samp.stop = True
    import psutil
    cp = [float(l.split(',')[1]) for l in open(os.path.join(RAW, 'sys_c1_%s.csv' % a.tag)) if float(l.split(',')[0]) >= e0 + a.warm]
    res['cpu_max'] = max(cp) if cp else None; res['cpu_samples'] = len(cp)
    json.dump(res, open(os.path.join(RAW, 'c1_harness_%s.json' % a.tag), 'w')); print(res)

if __name__ == '__main__':
    p = argparse.ArgumentParser(); sp = p.add_subparsers(dest='cmd')
    g = sp.add_parser('gen'); g.add_argument('--part', default='all')
    sp.add_parser('verify')
    r = sp.add_parser('run'); r.add_argument('--track', required=True); r.add_argument('--reps', default='1,2,3'); r.add_argument('--only', default=''); r.add_argument('--concs', default='1,4,32,80'); r.add_argument('--passes', default='1,2')
    c1 = sp.add_parser('c1'); c1.add_argument('--seconds', type=int, default=60); c1.add_argument('--warm', type=int, default=15); c1.add_argument('--tag', default='a')
    a = p.parse_args()
    {'gen': cmd_gen, 'verify': cmd_verify, 'run': cmd_run, 'c1': cmd_c1}[a.cmd](a)
