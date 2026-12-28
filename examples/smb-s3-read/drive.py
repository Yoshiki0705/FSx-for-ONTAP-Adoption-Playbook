import subprocess, sys, time
PY = r'C:\s3ab\py\python.exe'; H = r'C:\s3ab\smb_s3_read.py'
ORD = {1: ['SMB', 'STD', 'AP'], 2: ['AP', 'SMB', 'STD'], 3: ['SMB', 'STD', 'AP']}
def log(m): print(time.strftime('%H:%M:%S', time.gmtime()), m, flush=True)
def blk(track, rep, t):
    extra = ['--concs', '1,32', '--passes', '1'] if t == 'STD' else []
    log('wait 150s before %s r%d %s' % (track, rep, t)); time.sleep(150)
    r = subprocess.run([PY, '-u', H, 'run', '--track', track, '--reps', str(rep), '--only', t] + extra)
    log('rc=%d %s r%d %s' % (r.returncode, track, rep, t))
if sys.argv[1] == 'W':
    for rep in (1, 2, 3):
        for t in ORD[rep]: blk('W', rep, t)
else:
    for rep in (1, 2, 3):
        for t in [x for x in ORD[rep] if x != 'STD']: blk('R', rep, t)
log('DRIVE DONE ' + sys.argv[1])
