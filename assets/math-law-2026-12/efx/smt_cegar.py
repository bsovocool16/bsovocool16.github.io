"""Exact (rational) counterexample-guided search for additive-goods EFX counterexamples, using Z3.

Unknowns: v[i][g] > 0 rationals, each agent's values sum to 1, agent 0's goods sorted
(item symmetry). Every allocation in the cut set must violate EFX strictly:
   OR_{i, j != i, g in X_j}  v_i(X_j \\ g) > v_i(X_i).
UNSAT  => every additive instance with n agents and m goods has an EFX allocation (exact proof,
          given Z3's correctness; any set of cuts is sound).
SAT    => model v kills all cuts; exhaustive oracle then either finds EFX allocations of v (new cuts)
          or none (a genuine counterexample, re-checked in exact arithmetic).
"""
import sys, time, json
import numpy as np
import os
SYM_AGENTS = os.environ.get('SYM_AGENTS') == '1'
import z3
from fractions import Fraction
from efxcore import best_efx, exact_has_efx

def to_frac(val):
    if z3.is_rational_value(val):
        return Fraction(val.numerator_as_long(), val.denominator_as_long())
    return Fraction(val.approx(30).as_fraction())

def violation(v, n, m, assign):
    bundles = [[g for g in range(m) if assign[g] == j] for j in range(n)]
    disj = []
    for i in range(n):
        own = z3.Sum([v[i][h] for h in bundles[i]]) if bundles[i] else z3.RealVal(0)
        for j in range(n):
            if j == i: continue
            for g in bundles[j]:
                rest = [v[i][h] for h in bundles[j] if h != g]
                other = z3.Sum(rest) if rest else z3.RealVal(0)
                disj.append(other > own)
    return z3.Or(disj)

def run(n, m, log, per_iter=3, K=40, seed=0, extra=None, tri=False):
    v = [[z3.Real(f"v_{i}_{g}") for g in range(m)] for i in range(n)]
    s = z3.SolverFor("QF_LRA")
    s.set("random_seed", seed)
    for i in range(n):
        for g in range(m):
            s.add(v[i][g] > 0)
        if not tri:
            s.add(z3.Sum(v[i]) == 1)
    if tri:
        hi, mid, lo = z3.Reals("hi mid lo")
        s.add(hi == 1, mid < hi, lo < mid, lo > 0)
        for i in range(n):
            for g in range(m):
                s.add(z3.Or(v[i][g] == hi, v[i][g] == mid, v[i][g] == lo))
    for g in range(m - 1):
        s.add(v[0][g] >= v[0][g + 1])
    if extra: extra(s, v)
    if SYM_AGENTS:
        # agents 1..n-1 are interchangeable once agent 0 fixes the item order: sort them by value of good 0
        for i in range(1, n - 1):
            s.add(v[i][0] >= v[i + 1][0])
    t0 = time.time(); cuts = 0; it = 0
    while True:
        r = s.check()
        if r == z3.unsat:
            print(json.dumps({"event": "UNSAT_no_counterexample", "n": n, "m": m, "cuts": cuts, "iters": it,
                              "elapsed": round(time.time()-t0, 1)}), file=log, flush=True)
            return "unsat", cuts
        if r != z3.sat:
            print(json.dumps({"event": "unknown", "reason": s.reason_unknown()}), file=log, flush=True)
            return "unknown", cuts
        mdl = s.model()
        vq = [[to_frac(mdl.eval(v[i][g], model_completion=True)) for g in range(m)] for i in range(n)]
        vf = np.array([[float(x) for x in row] for row in vq])
        vf = vf / vf.sum(axis=1, keepdims=True)
        cnt, sl, al = best_efx(vf, K)
        order = np.argsort(-sl)
        added = 0
        for r_ in order:
            if sl[r_] < -1e17: continue
            s.add(violation(v, n, m, al[r_].tolist())); cuts += 1; added += 1
            if added >= per_iter: break
        if cnt == 0 or added == 0:
            exact = exact_has_efx(vq) if n ** m <= 5_000_000 else "skipped"
            print(json.dumps({"event": "CANDIDATE", "n": n, "m": m, "v": [[str(x) for x in row] for row in vq],
                              "exact_efx_alloc": None if exact is None else str(exact)}), file=log, flush=True)
            if exact is None:
                return "counterexample", vq
            s.add(violation(v, n, m, list(exact))); cuts += 1
        it += 1
        if it % 25 == 0:
            print(json.dumps({"event": "iter", "n": n, "m": m, "iter": it, "cuts": cuts, "efx_count_last": int(cnt),
                              "best_slack_last": float(sl.max()), "elapsed": round(time.time()-t0, 1)}), file=log, flush=True)

if __name__ == "__main__":
    n, m, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    with open(out, "a") as f:
        print(json.dumps({"event": "start", "n": n, "m": m, "mode": sys.argv[4] if len(sys.argv) > 4 else "general", "time": time.ctime()}), file=f, flush=True)
        run(n, m, f, tri=len(sys.argv) > 4 and sys.argv[4] == "tri")
