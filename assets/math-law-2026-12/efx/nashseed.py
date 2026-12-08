"""Seeded hill-climb for the Nash price of EFX: start from a given instance (padded with
new parties/items) and minimise the ratio with multiplicative perturbations."""
import sys, json, time
import numpy as np
from nashprice import ratio
def climb(v, secs, seed):
    rng = np.random.default_rng(seed); t0 = time.time()
    f = ratio(v); best_v, best = v.copy(), f
    sigma = 0.3; stall = 0
    while time.time() - t0 < secs:
        mask = rng.random(v.shape) < rng.choice([0.1, 0.3])
        w = np.maximum(v * np.exp(sigma * rng.standard_normal(v.shape) * mask), 1e-9)
        fw = ratio(w)
        if fw <= f:
            v, f = w, fw
            if f < best - 1e-12: best, best_v, stall = f, v.copy(), 0
            else: stall += 1
        else: stall += 1
        if stall > 400:
            sigma = max(sigma * 0.5, 1e-4) if sigma > 1e-3 else 0.3; stall = 0
            v, f = best_v.copy(), best
    return best, best_v
if __name__ == "__main__":
    src = json.loads(sys.argv[1]); n, m, secs, seed = int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
    v0 = np.array(src, dtype=float); n0, m0 = v0.shape
    rng = np.random.default_rng(seed)
    v = np.full((n, m), 1e-4) * rng.random((n, m))
    v[:n0, :m0] = v0 + 1e-6
    for k in range(n0, n):           # new parties each get a private item they love
        v[k, m0 + (k - n0)] = 1.0
    best, bv = climb(v, secs, seed)
    print(json.dumps({"n": n, "m": m, "worst_ratio": best, "v": (bv / bv.sum(axis=1, keepdims=True)).tolist()}))
