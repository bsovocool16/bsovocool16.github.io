"""Core EFX routines for additive goods: fast search for EFX allocations (numba),
exact rational verification."""
import numpy as np
from numba import njit
from fractions import Fraction

@njit(cache=True)
def _is_efx(v, assign, n, m, tol):
    val = np.zeros((n, n))
    mn = np.full((n, n), 1e18)
    for g in range(m):
        j = assign[g]
        for i in range(n):
            val[i, j] += v[i, g]
            if v[i, g] < mn[i, j]:
                mn[i, j] = v[i, g]
    for i in range(n):
        for j in range(n):
            if i != j and mn[i, j] < 1e17:
                if val[i, i] + tol < val[i, j] - mn[i, j]:
                    return False
    return True

@njit(cache=True)
def find_efx(v, max_found, tol, start):
    """Enumerate all n^m allocations (starting at offset `start`, wrapping) and return
    up to max_found EFX allocations as rows of goods->agent. Returns (k, out)."""
    n, m = v.shape
    total = n ** m
    out = np.zeros((max_found, m), dtype=np.int64)
    k = 0
    assign = np.zeros(m, dtype=np.int64)
    for t in range(total):
        code = (start + t) % total
        c = code
        for g in range(m):
            assign[g] = c % n
            c //= n
        if _is_efx(v, assign, n, m, tol):
            out[k, :] = assign
            k += 1
            if k >= max_found:
                break
    return k, out

def exact_has_efx(vq):
    """vq: list of lists of Fractions/ints. Exhaustive exact check. Returns an EFX allocation or None."""
    n, m = len(vq), len(vq[0])
    import itertools
    for assign in itertools.product(range(n), repeat=m):
        ok = True
        for i in range(n):
            bundles = [[g for g in range(m) if assign[g] == j] for j in range(n)]
            vi_own = sum(vq[i][g] for g in bundles[i])
            for j in range(n):
                if j == i or not bundles[j]:
                    continue
                vij = sum(vq[i][g] for g in bundles[j])
                if vi_own < vij - min(vq[i][g] for g in bundles[j]):
                    ok = False; break
            if not ok: break
        if ok:
            return assign
    return None

@njit(cache=True)
def efx_slack(v, assign, n, m):
    val = np.zeros((n, n))
    mn = np.full((n, n), 1e18)
    for g in range(m):
        j = assign[g]
        for i in range(n):
            val[i, j] += v[i, g]
            if v[i, g] < mn[i, j]:
                mn[i, j] = v[i, g]
    s = 1e18
    for i in range(n):
        for j in range(n):
            if i != j and mn[i, j] < 1e17:
                d = val[i, i] - (val[i, j] - mn[i, j])
                if d < s:
                    s = d
    return s

@njit(cache=True)
def best_efx(v, K):
    """Exhaustive: return the K EFX allocations with the largest slack (min over agent pairs of
    v_i(X_i) - max_g v_i(X_j \\ g)). Returns (count_efx, slacks, allocs)."""
    n, m = v.shape
    total = n ** m
    best_s = np.full(K, -1e18)
    best_a = np.zeros((K, m), dtype=np.int64)
    assign = np.zeros(m, dtype=np.int64)
    cnt = 0
    for code in range(total):
        c = code
        for g in range(m):
            assign[g] = c % n
            c //= n
        s = efx_slack(v, assign, n, m)
        if s >= 0:
            cnt += 1
            # insert if better than worst kept
            w = 0
            for r in range(1, K):
                if best_s[r] < best_s[w]:
                    w = r
            if s > best_s[w]:
                best_s[w] = s
                best_a[w, :] = assign
    return cnt, best_s, best_a
