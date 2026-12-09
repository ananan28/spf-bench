import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ, QLOCK_MAX="28800", PYTHONIOENCODING="utf-8")
log = open(os.path.join(HERE, "ab", "drv3.out"), "ab")
p = subprocess.Popen([sys.executable, "-u", "marathon1208.py", "--only", "S20,S16"],
                     cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT,
                     creationflags=0x00000008 | 0x00000200)
print("driver3 pid", p.pid)
