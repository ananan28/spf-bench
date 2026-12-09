"""活档案能不能被改名？这是 1207 磁盘钩子的安全绳是否成立的直接判据。"""
import os,shutil,subprocess,sys,time
sys.stdout.reconfigure(encoding="utf-8",errors="replace")
CHROME=r"C:\Program Files\Google\Chrome\Application\chrome.exe"
base=os.path.join(os.environ["TEMP"],"renametest_%d"%int(time.time()))
os.makedirs(base,exist_ok=True)
p=os.path.join(base,"uc_liveprobe")
pr=subprocess.Popen([CHROME,"--user-data-dir="+p,"--app=about:blank","--no-first-run",
    "--no-default-browser-check","--window-position=-32000,-32000","--window-size=400,300"],
    creationflags=0x08000000)
time.sleep(6.0)
print("chrome 起了 pid=",pr.pid,"档案存在=",os.path.isdir(p))
dst=p+".__gc__"
try:
    os.rename(p,dst); ok=True
except OSError as ex:
    ok=False; err="%s:%s"%(type(ex).__name__,str(ex)[:90])
print("活档案改名结果:", "成功 ← 钩子能在浏览器活着时抽走档案" if ok else "失败(被拒) ← 安全绳成立")
if not ok: print("   错误:",err)
# 改名成功后 Chrome 还活着吗？再等 4 秒看进程
time.sleep(4)
alive=pr.poll() is None
print("4 秒后 chrome 进程仍活着:",alive)
if ok:
    try: os.rename(dst,p)
    except OSError: pass
try:
    pr.terminate(); time.sleep(2)
    if pr.poll() is None: pr.kill()
except OSError: pass
shutil.rmtree(base,ignore_errors=True)
print("清理完成，临时夹已删:",not os.path.exists(base))
