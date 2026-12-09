"""Lower-bound search for the Nash price of EFX: ratio = max over EFX allocations of Nash welfare
(geometric mean) / max over all allocations. Minimise the ratio over additive valuations."""
import sys, json, time
import numpy as np
from numba import njit
from efxcore import efx_slack

@njit(cache=True)
def ratio(v):
    n, m = v.shape
    total = n ** m
    assign = np.zeros(m, dtype=np.int64)
    best_all = -1e18; best_efx = -1e18
    for code in range(total):
        c = code
        for g in range(m):
            assign[g] = c % n; c //= n
        u = np.zeros(n)
        for g in range(m):
            u[assign[g]] += v[assign[g], g]
        lw = 0.0
        for i in range(n):
            lw += np.log(max(u[i], 1e-300))
        if lw > best_all: best_all = lw
        if lw > best_efx and efx_slack(v, assign, n, m) >= -1e-12:
            best_efx = lw
    return np.exp((best_efx - best_all) / n)

def hunt(n, m, secs, seed):
    rng = np.random.default_rng(seed); t0 = time.time(); gb = 2.0; gv = None
    while time.time() - t0 < secs:
        v = rng.dirichlet(np.full(m, rng.choice([0.2, 0.5, 1.0])), size=n) + 1e-6
        f = ratio(v); sigma = 0.5; stall = 0
        while stall < 200 and time.time() - t0 < secs:
            w = v * np.exp(sigma * rng.standard_normal(v.shape) * (rng.random(v.shape) < 0.4)); w = np.maximum(w, 1e-9)
            fw = ratio(w)
            if fw < f: v, f, stall = w, fw, 0
            else:
                stall += 1
                if stall % 50 == 0: sigma *= 0.5
        if f < gb: gb, gv = f, v.copy()
    return gb, gv

if __name__ == "__main__":
    n, m, secs = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
    gb, gv = hunt(n, m, secs, int(sys.argv[4]) if len(sys.argv) > 4 else 0)
    print(json.dumps({"n": n, "m": m, "worst_ratio": gb, "v": (gv / gv.sum(axis=1, keepdims=True)).round(4).tolist()}))
