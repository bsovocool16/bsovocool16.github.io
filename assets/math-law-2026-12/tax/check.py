"""Brute-force cross-check of the reductions in the tax-planning NP-hardness note.

Model (year-end straddle plan):
  gain positions g with unrecognized gain w[g]   (taxpayer chooses which to close: set T)
  loss legs l with realized loss v[l], forced closed at year end, offsetting N[l] (subset of gains)
  §1092(a)(1): loss on l is recognized only to the extent it exceeds unrecognized gain in
  offsetting positions still open at year end.
  Two readings of how open gain is counted:
    'double' : each loss compares against ALL open offsetting gain (statute's literal text)
    'shared' : open gain can defer at most its own amount in total (max-flow allocation)
  Recognized net capital gain R(T) = sum_{g in T} w[g] - recognized losses.
  Expiring carryover C. Plan is 'clean' iff R(T) == C (carryover fully used, zero tax).
"""
import itertools, random, sys
from collections import deque

def maxflow(cap, s, t, n):
    flow = 0
    res = [row[:] for row in cap]
    while True:
        par = [-1]*n; par[s] = s; q = deque([s])
        while q and par[t] == -1:
            u = q.popleft()
            for x in range(n):
                if par[x] == -1 and res[u][x] > 0:
                    par[x] = u; q.append(x)
        if par[t] == -1: return flow
        b = float('inf'); x = t
        while x != s: b = min(b, res[par[x]][x]); x = par[x]
        x = t
        while x != s: res[par[x]][x] -= b; res[x][par[x]] += b; x = par[x]
        flow += b

def recognized(w, v, N, T, mode):
    gain = sum(w[g] for g in T)
    if mode == 'double':
        loss = sum(max(0, v[l] - sum(w[g] for g in N[l] if g not in T)) for l in range(len(v)))
    else:
        nG, nL = len(w), len(v); n = nG + nL + 2; s, t = n-2, n-1
        cap = [[0]*n for _ in range(n)]
        for l in range(nL):
            cap[s][nG+l] = v[l]
            for g in N[l]:
                if g not in T: cap[nG+l][g] = 10**18
        for g in range(nG):
            if g not in T: cap[g][t] = w[g]
        deferred = maxflow(cap, s, t, n)
        loss = sum(v) - deferred
    return gain - loss

def clique_reduction(nV, edges, k):
    E = len(edges); v = 1; K = k*(k-1)//2
    B = v*(E + K) + 1   # same B as the Lean file
    w = [B]*nV; vv = [v]*E; N = [set(e) for e in edges]
    C = B*k - v*K
    return w, vv, N, C

def has_clique(nV, edges, k):
    es = set(map(frozenset, edges))
    return any(all(frozenset(p) in es for p in itertools.combinations(S, 2))
               for S in itertools.combinations(range(nV), k))

def exists_clean(w, v, N, C, mode):
    nG = len(w)
    return any(recognized(w, v, N, set(T), mode) == C
               for r in range(nG+1) for T in itertools.combinations(range(nG), r))

def test_clique(trials, rng):
    for _ in range(trials):
        nV = rng.randint(1, 6)
        allp = list(itertools.combinations(range(nV), 2))
        edges = [p for p in allp if rng.random() < rng.random()]
        k = rng.randint(0, nV)
        w, v, N, C = clique_reduction(nV, edges, k)
        truth = has_clique(nV, edges, k)
        for mode in ('double', 'shared'):
            got = exists_clean(w, v, N, C, mode)
            assert got == truth, (nV, edges, k, mode, got, truth)
    print(f"clique reduction: {trials} random graphs agree under both readings")

def test_subset_sum(trials, rng):
    for _ in range(trials):
        n = rng.randint(0, 7); a = [rng.randint(1, 20) for _ in range(n)]; t = rng.randint(0, 60)
        truth = any(sum(c) == t for r in range(n+1) for c in itertools.combinations(a, r))
        got = exists_clean(a, [], [], t, 'double')
        assert got == truth
    print(f"subset-sum reduction (no straddles): {trials} instances agree")

def test_submodular(trials, rng):
    # Uncapped objective under the literal reading: R(T) is submodular in T,
    # so minimizing recognized net gain is polynomial (submodular minimization).
    for _ in range(trials):
        nG = rng.randint(1, 5); nL = rng.randint(0, 5)
        w = [rng.randint(0, 9) for _ in range(nG)]; v = [rng.randint(0, 15) for _ in range(nL)]
        N = [set(g for g in range(nG) if rng.random() < .5) for _ in range(nL)]
        sets = [frozenset(T) for r in range(nG+1) for T in itertools.combinations(range(nG), r)]
        f = {T: recognized(w, v, N, T, 'double') for T in sets}
        for A in sets:
            for Bs in sets:
                assert f[A] + f[Bs] >= f[A | Bs] + f[A & Bs], (w, v, N, A, Bs)
    print(f"submodularity of uncapped objective: {trials} random instances, all pairs checked")

if __name__ == '__main__':
    rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    test_subset_sum(300, rng)
    test_clique(400, rng)
    test_submodular(200, rng)

def test_shared_submodular(trials, rng):
    for _ in range(trials):
        nG = rng.randint(1, 4); nL = rng.randint(0, 4)
        w = [rng.randint(0, 9) for _ in range(nG)]; v = [rng.randint(0, 15) for _ in range(nL)]
        N = [set(g for g in range(nG) if rng.random() < .5) for _ in range(nL)]
        sets = [frozenset(T) for r in range(nG+1) for T in itertools.combinations(range(nG), r)]
        f = {T: recognized(w, v, N, T, 'shared') for T in sets}
        for A in sets:
            for Bs in sets:
                assert f[A] + f[Bs] >= f[A | Bs] + f[A & Bs]
        assert min(f.values()) == f[frozenset()]   # under the shared reading, closing nothing is optimal
    print(f"shared reading: submodular and empty plan optimal on {trials} instances")

if __name__ == '__main__':
    test_shared_submodular(150, random.Random(7))
