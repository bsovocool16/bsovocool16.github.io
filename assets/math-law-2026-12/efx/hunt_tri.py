"""Discrete hunt over tri-valued additive goods: every v_i(g) is one of three levels {hi, mid, lo}.
Motivated by He & Tao (2026): tri-valued additive CHORES already break EFX at 4 agents / 13 items.
Objective is the exact f(v) = max over all allocations of EFX slack (normalised per agent)."""
import sys, json, time
import numpy as np
from hunt import f_obj

def run(n, m, seconds, log, seed):
    rng = np.random.default_rng(seed)
    t0 = time.time(); gbest = 1e9
    while time.time() - t0 < seconds:
        r = rng.choice([2.0, 3.0, 5.0, 10.0, 30.0])
        lo = rng.choice([0.05, 0.2, 1.0 / r])
        levels = np.array([r, 1.0, lo])
        L = rng.integers(0, 3, size=(n, m))
        def f(L):
            v = levels[L]; return f_obj(v / v.sum(axis=1, keepdims=True))
        fv = f(L); stall = 0
        while stall < 150 and time.time() - t0 < seconds:
            L2 = L.copy()
            for _ in range(rng.integers(1, 3)):
                L2[rng.integers(n), rng.integers(m)] = rng.integers(3)
            fw = f(L2)
            if fw <= fv:
                stall = 0 if fw < fv else stall + 1
                L, fv = L2, fw
            else:
                stall += 1
        if fv < gbest:
            gbest = fv
            print(json.dumps({"event": "best", "n": n, "m": m, "f": fv, "levels": levels.tolist(), "L": L.tolist(),
                              "t": round(time.time() - t0)}), file=log, flush=True)
        if fv < 0:
            print(json.dumps({"event": "CANDIDATE", "levels": levels.tolist(), "L": L.tolist()}), file=log, flush=True)
    print(json.dumps({"event": "done", "best": gbest}), file=log, flush=True)

if __name__ == "__main__":
    n, m, secs, out = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    with open(out, "a") as fh:
        run(n, m, secs, fh, int(sys.argv[5]) if len(sys.argv) > 5 else 0)
