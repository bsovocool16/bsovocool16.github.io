"""Adversarial hunt for additive EFX counterexamples at sizes beyond exact search.
Objective f(v) = max over all n^m allocations of EFX slack (min_{i,j} v_i(X_i) - max_g v_i(X_j\\g)),
with each agent's values normalised to sum 1. f(v) < 0 means v is a counterexample.
Minimise f by multiplicative random perturbation with restarts; log the hardest instances."""
import sys, json, time
import numpy as np
from numba import njit, prange
from efxcore import efx_slack

@njit(parallel=True, cache=True)
def f_obj(v):
    n, m = v.shape
    total = n ** m
    nchunk = 64
    best = np.full(nchunk, -1e18)
    step = (total + nchunk - 1) // nchunk
    for ch in prange(nchunk):
        assign = np.zeros(m, dtype=np.int64)
        b = -1e18
        for code in range(ch * step, min(total, (ch + 1) * step)):
            c = code
            for g in range(m):
                assign[g] = c % n
                c //= n
            s = efx_slack(v, assign, n, m)
            if s > b:
                b = s
        best[ch] = b
    return best.max()

def norm(v):
    return v / v.sum(axis=1, keepdims=True)

def hunt(n, m, seconds, log, seed):
    rng = np.random.default_rng(seed)
    t0 = time.time(); best_global = 1e9
    while time.time() - t0 < seconds:
        v = norm(rng.dirichlet(np.full(m, rng.choice([0.3, 1.0, 3.0])), size=n) + 1e-4)
        fv = f_obj(v); sigma = 0.3; stall = 0
        while stall < 300 and time.time() - t0 < seconds:
            w = v * np.exp(sigma * rng.standard_normal(v.shape) * (rng.random(v.shape) < 0.3))
            w = norm(np.maximum(w, 1e-6))
            fw = f_obj(w)
            if fw < fv:
                v, fv, stall = w, fw, 0
            else:
                stall += 1
                if stall % 60 == 0: sigma *= 0.5
        if fv < best_global:
            best_global = fv
            print(json.dumps({"event": "best", "n": n, "m": m, "f": fv, "v": v.tolist(), "t": round(time.time() - t0)}), file=log, flush=True)
        if fv < 0:
            print(json.dumps({"event": "CANDIDATE", "v": v.tolist()}), file=log, flush=True)
    print(json.dumps({"event": "done", "best": best_global}), file=log, flush=True)

if __name__ == "__main__":
    n, m, secs, out = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
    with open(out, "a") as f:
        hunt(n, m, secs, f, int(sys.argv[5]) if len(sys.argv) > 5 else 0)
