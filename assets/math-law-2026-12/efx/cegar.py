"""Counterexample-guided search for additive EFX counterexamples.

Master problem (MILP): find additive valuations v (rows sum to 1, every good worth >= delta
to everyone) maximising delta such that every allocation in the cut set S fails EFX by
margin delta.  Oracle: exhaustively search for an EFX allocation of the master's v; if one
exists, add it to S.  If the master's optimum delta is 0, no additive counterexample of
this size exists (up to solver tolerance); if the oracle finds none, we have a candidate
counterexample, re-verified in exact arithmetic.
"""
import sys, time, json
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
from efxcore import find_efx

def build_and_solve(n, m, S, time_limit):
    nv = n * m  # v[i,g] index i*m+g ; then delta ; then z's
    D = nv
    zspecs = []  # (alloc_idx, i, j, g)
    for a, assign in enumerate(S):
        bundles = [[g for g in range(m) if assign[g] == j] for j in range(n)]
        for i in range(n):
            for j in range(n):
                if j == i:
                    continue
                for g in bundles[j]:
                    zspecs.append((a, i, j, g, bundles))
    nz = len(zspecs)
    N = nv + 1 + nz
    rows = []  # (coeff dict, lb, ub)
    # row sums
    for i in range(n):
        rows.append(({i*m+g: 1.0 for g in range(m)}, 1.0, 1.0))
    # each good >= delta
    for i in range(n):
        for g in range(m):
            rows.append(({i*m+g: 1.0, D: -1.0}, 0.0, np.inf))
    # symmetry: agent 0 values goods in nonincreasing order
    for g in range(m-1):
        rows.append(({0*m+g: 1.0, 0*m+g+1: -1.0}, 0.0, np.inf))
    # disjunction rows
    M = 3.0
    per_alloc = {}
    for k, (a, i, j, g, bundles) in enumerate(zspecs):
        zi = nv + 1 + k
        per_alloc.setdefault(a, []).append(zi)
        coef = {}
        for h in bundles[j]:
            if h != g:
                coef[i*m+h] = coef.get(i*m+h, 0) + 1.0
        for h in bundles[i]:
            coef[i*m+h] = coef.get(i*m+h, 0) - 1.0
        coef[D] = coef.get(D, 0) - 1.0
        coef[zi] = -M
        rows.append((coef, -M, np.inf))
    for a, zs in per_alloc.items():
        rows.append(({z: 1.0 for z in zs}, 1.0, np.inf))
    A = lil_matrix((len(rows), N))
    lb = np.empty(len(rows)); ub = np.empty(len(rows))
    for r, (coef, l, u) in enumerate(rows):
        for c, x in coef.items():
            A[r, c] = x
        lb[r] = l; ub[r] = u
    c = np.zeros(N); c[D] = -1.0
    integrality = np.zeros(N); integrality[nv+1:] = 1
    lo = np.zeros(N); hi = np.ones(N)
    res = milp(c, constraints=LinearConstraint(A.tocsr(), lb, ub), integrality=integrality,
               bounds=Bounds(lo, hi), options={"time_limit": time_limit, "disp": False})
    if res.x is None:
        return None, None, res
    v = res.x[:nv].reshape(n, m)
    return v, res.x[D], res

def run(n, m, max_iter=100000, per_iter=4, time_limit=600, log=None, seed=0):
    rng = np.random.default_rng(seed)
    S = []
    t0 = time.time()
    v = rng.dirichlet(np.ones(m), size=n)
    for it in range(max_iter):
        start = int(rng.integers(0, n**m))
        k, out = find_efx(v, per_iter, 1e-12, start)
        if k == 0:
            msg = {"event": "candidate", "n": n, "m": m, "iter": it, "v": v.tolist()}
            print(json.dumps(msg), file=log, flush=True)
            return "candidate", v, S
        for r in range(k):
            S.append(out[r].tolist())
        v2, delta, res = build_and_solve(n, m, S, time_limit)
        if v2 is None:
            print(json.dumps({"event": "master_fail", "iter": it, "status": res.status, "msg": res.message}), file=log, flush=True)
            return "master_fail", None, S
        if it % 10 == 0 or delta < 1e-7:
            print(json.dumps({"event": "iter", "n": n, "m": m, "iter": it, "cuts": len(S), "delta": delta,
                              "mip_status": int(res.status), "elapsed": round(time.time()-t0, 1)}), file=log, flush=True)
        if delta < 1e-7:
            print(json.dumps({"event": "no_counterexample", "n": n, "m": m, "cuts": len(S), "elapsed": round(time.time()-t0,1),
                              "proven_optimal": int(res.status) == 0}), file=log, flush=True)
            return "none", None, S
        v = v2
    return "maxiter", v, S

if __name__ == "__main__":
    n, m = int(sys.argv[1]), int(sys.argv[2])
    out = sys.argv[3]
    with open(out, "a") as f:
        status, v, S = run(n, m, log=f)
        json.dump({"status": status, "cuts": S, "v": None if v is None else v.tolist()}, open(out + ".final.json", "w"))
