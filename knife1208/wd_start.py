import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ, WD_INTERVAL="20", WD_FLOOR="2.5", WD_DISK="8.0", PYTHONIOENCODING="utf-8")
out = open(os.path.join(HERE, "ab", "watchdog.out"), "ab")
p = subprocess.Popen([sys.executable, "-u", os.path.join(HERE, "watchdog1208.py")],
                     cwd=HERE, env=env, stdout=out, stderr=subprocess.STDOUT,
                     creationflags=0x00000008 | 0x00000200)
print("哨 pid", p.pid)
