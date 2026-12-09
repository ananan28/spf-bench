import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ, QLOCK_MAX="28800", PYTHONIOENCODING="utf-8")
log = open(os.path.join(HERE, "ab", "drv5.out"), "ab")
p = subprocess.Popen([sys.executable, "-u", "marathon1208.py", "--only",
                      "C60,C30,C90,C12,T1,T2,TN,S20,S16"], cwd=HERE, env=env,
                     stdout=log, stderr=subprocess.STDOUT,
                     creationflags=0x00000008 | 0x00000200)
print("driver5 pid", p.pid)
