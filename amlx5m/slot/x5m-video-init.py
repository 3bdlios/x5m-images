#!/usr/bin/env python3
"""User-approved 2026-12-16: CE rc2 video-TEE preload on the ORIGINAL ab346 kernel with real RPMB.
Same files that succeeded on CE 5.15.196 (TEE_Video_Load_FW success). RAM chroot sees only
tee0/teepriv0/mmcblk0rpmb/null/urandom; no MMC block devices. Supplicant stays running on success.
amlx5m (FARES3NZI): the logs are in /run (RAM); no sync, it made the whole boot wait on the USB flash."""
import hashlib,json,os,shutil,stat,subprocess,time
from pathlib import Path
src=Path('/usr/lib/x5m/tee');root=Path('/tmp/x5m-video-root');L=Path('/run/x5m/video-logs')
expected={
 'tee-supplicant':'e448b853e10221401986c9ed3cd6b2875bfa15e7387f7805896552106d05b549',
 'tee_preload_fw':'d223f85dd393fa6c1d7b866ee14b4c481daded7c6055d883f058fd5e2fa93a26',
 'libteec.so.1.0.0':'4eaa8f2e9078da3f90d94c75230681a998017d7d28839243205e71399c41dd4c',
 'libtee_preload_fw.so':'134d9644aa19c70bf6aaf14e9d44ea5a39e87cc00f1c3e3b2c96e90b911b89f6',
 '526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta':'091723ef41536b1d38b415829b5537154dee5462632e850417c958ee0eccc0c1',
 'video_ucode.bin':'aad213face79daac58632bd2624ceb0f8410be2d4dce1444b3c13e1dee0907b4'}
L.mkdir(parents=True,exist_ok=True)
def stage(s):
 with open(L/'stages.txt','a') as f:f.write(f'{time.monotonic():.2f} {s}\n')
for n,h in expected.items():assert hashlib.sha256((src/n).read_bytes()).hexdigest()==h,n
if root.exists():shutil.rmtree(root)
for d in ['lib','bin','dev','var/lib/tee','data/tee','lib/firmware/video','usr/lib/optee_armtz','lib/optee_armtz','var/lib/optee_armtz','var/run','tmp']:(root/d).mkdir(parents=True,exist_ok=True)
for n in ['ld-linux-aarch64.so.1','libc.so.6','libpthread.so.0','librt.so.1','libdl.so.2']:shutil.copy2(Path('/lib')/n,root/'lib'/n)
for n in ['libteec.so.1.0.0','libtee_preload_fw.so']:shutil.copy2(src/n,root/'lib'/n)
(root/'lib/libteec.so.1').symlink_to('libteec.so.1.0.0')
for n in ['tee-supplicant','tee_preload_fw']:shutil.copy2(src/n,root/'bin'/n);(root/'bin'/n).chmod(0o755)
for t in ['usr/lib/optee_armtz','lib/optee_armtz','var/lib/optee_armtz']:shutil.copy2(src/'526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta',root/t)
shutil.copy2(src/'video_ucode.bin',root/'lib/firmware/video/video_ucode.bin')
for n in ['tee0','teepriv0','mmcblk0rpmb','null','urandom']:
 st=Path('/dev',n).stat();assert stat.S_ISCHR(st.st_mode),n;os.mknod(root/'dev'/n,stat.S_IFCHR|0o600,st.st_rdev)
assert not any(stat.S_ISBLK((root/'dev'/p).lstat().st_mode) for p in os.listdir(root/'dev'))
env={'PATH':'/bin','LD_LIBRARY_PATH':'/lib'};CH=shutil.which('chroot')
stage('root-ready real-rpmb')
boot_complete=Path('/sys/class/tee_info/sys_boot_complete')
if boot_complete.exists():
 boot_complete.write_text('1\n');stage('boot-complete-notified')
# amlx5m (FARES3NZI): no fixed waits. Only an old supplicant needs the second to go away,
# and the new one is ready once it holds /dev/teepriv0 (the fixed 5 s cost every start).
def holds_teepriv(pid):
 try:return any(os.readlink(f'/proc/{pid}/fd/{fd}').endswith('teepriv0') for fd in os.listdir(f'/proc/{pid}/fd'))
 except OSError:return False
if subprocess.run(['killall','tee-supplicant']).returncode==0:time.sleep(1)
slog=open(L/'supplicant.txt','w')
supp=subprocess.Popen([CH,str(root),'/bin/tee-supplicant'],env=env,stdout=slog,stderr=slog,start_new_session=True)
until=time.monotonic()+5
while time.monotonic()<until and supp.poll() is None and not holds_teepriv(supp.pid):time.sleep(0.05)
time.sleep(0.2)
stage(f'supplicant pid={supp.pid} alive={supp.poll() is None} ready={holds_teepriv(supp.pid)}')
for attempt in range(3):
 with open(L/'preload.txt','w') as plog:
  pre=subprocess.Popen([CH,str(root),'/bin/tee_preload_fw','/lib/firmware/video/video_ucode.bin'],env=env,stdout=plog,stderr=plog)
  try:rc=pre.wait(timeout=25)
  except subprocess.TimeoutExpired:pre.kill();rc='timeout'
 stage(f'preload-rc={rc} attempt={attempt+1}')
 if rc==0 and 'preload video fw ok' in (L/'preload.txt').read_text():break
 time.sleep(0.5)
subprocess.run('dmesg | tail -60',shell=True,stdout=open(L/'dmesg-after.txt','w'))
ok=rc==0 and 'preload video fw ok' in (L/'preload.txt').read_text()
if not ok:
 if supp.poll() is None:supp.terminate()
 stage('no video firmware: the decoder stays without it until the next start')
(Path('/run/x5m')).mkdir(parents=True,exist_ok=True)
if ok:Path('/run/x5m/tee-supplicant.pid').write_text(str(supp.pid))
stage(f'finished ok={ok}')
print(json.dumps({'preload_rc':rc,'ok':ok,'supplicant_pid':supp.pid if ok else None}),flush=True)

if ok:
 Path('/sys/module/firmware/parameters/dos_tee_enabled').write_text('Y\n')
 Path('/sys/class/vdec/vdec_vfm_path').write_text('deinterlace amvideo\n')
 Path('/run/x5m/video-ready').write_text('CoreELEC S905X5M TEE firmware loaded\n')
else:
 raise SystemExit(1)
