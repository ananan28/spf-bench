"""给 _nav_race 装增量秒表：分车道、导航前后各读一次中继字节。"""
import time
rows = []
def install(spf):
    orig = spf.Lane._nav_race
    async def timed(self, target):
        rl = getattr(self, "relay", None)
        b0 = getattr(rl, "bytes_transferred", None)
        t0 = time.time()
        hung = await orig(self, target)
        dt = round(time.time() - t0, 1)
        b1 = getattr(rl, "bytes_transferred", None)
        live = None
        try:
            live = len(getattr(rl, "_live_socks") or [])
        except BaseException:
            pass
        delta = (b1 - b0) if (b0 is not None and b1 is not None) else None
        rows.append([id(self) % 10000, getattr(self, "idx", None), dt, bool(hung),
                     delta, b1, live, (getattr(self, "ip") or "")[:2]])
        return hung
    spf.Lane._nav_race = timed
    return rows
