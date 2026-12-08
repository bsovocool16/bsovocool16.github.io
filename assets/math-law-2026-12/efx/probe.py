"""Start from a tight instance (f = 0) and try to push f below 0 with small continuous perturbations."""
import json, sys, time
import numpy as np
from hunt import f_obj
from efxcore import best_efx
d = json.loads(open(sys.argv[1]).read())
levels = np.array(d["levels"]); L = np.array(d["L"])
v0 = levels[L]; v0 = v0 / v0.sum(axis=1, keepdims=True)
print("f0", f_obj(v0), flush=True)
cnt, sl, al = best_efx(v0, 5)
print("EFX allocations at v0:", cnt, flush=True)
rng = np.random.default_rng(0)
best = f_obj(v0); v = v0.copy(); t0 = time.time()
for sigma in [1e-2, 3e-3, 1e-3, 3e-4]:
    for k in range(int(sys.argv[2])):
        w = v * np.exp(sigma * rng.standard_normal(v.shape)); w /= w.sum(axis=1, keepdims=True)
        fw = f_obj(w)
        if fw < best:
            best, v = fw, w
            print(json.dumps({"sigma": sigma, "k": k, "f": best}), flush=True)
            if best < 0:
                print("NEGATIVE", json.dumps(v.tolist()), flush=True); sys.exit()
print("final", best, time.time() - t0)
