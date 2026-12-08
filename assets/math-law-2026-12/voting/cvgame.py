"""Cumulative voting (DGCL §214) as a finite game, plus approval-based
proportionality axioms (JR / PJR / EJR and a Droop-quota variant).

Model
-----
* voters i = 0..n-1 hold integer shares w[i]; N = sum(w).
* k seats.  Under §214 each holder gets w[i] * k votes and may spread them
  over candidates in any integer amounts.
* winners = top-k candidates by total votes; ties broken by a fixed order
  (lower candidate index wins).  Results that need adversarial ties say so.
* each voter has an approval set A[i]; utility u_i(W) = |A[i] ∩ W|.
"""
from itertools import combinations, product
from functools import lru_cache
from fractions import Fraction


@lru_cache(maxsize=None)
def compositions(total, m):
    """All ways to put `total` identical votes on m candidates."""
    if m == 1:
        return ((total,),)
    out = []
    for first in range(total + 1):
        for rest in compositions(total - first, m - 1):
            out.append((first,) + rest)
    return tuple(out)


def winners(totals, k):
    order = sorted(range(len(totals)), key=lambda c: (-totals[c], c))
    return frozenset(order[:k])


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def utility(A, W):
    return len(A & W)


# ---------------------------------------------------------------- axioms
def cohesive_groups(A, w, k, m, quota_ok):
    """Yield (group, ell, common) with group weight passing quota_ok(weight, ell)
    and |common approvals| >= ell.  Exponential; fine for n <= 6."""
    n = len(A)
    for r in range(1, n + 1):
        for G in combinations(range(n), r):
            common = frozenset.intersection(*(A[i] for i in G))
            wt = sum(w[i] for i in G)
            for ell in range(1, min(k, len(common)) + 1):
                if quota_ok(wt, ell):
                    yield G, ell, common


def hare(N, k):
    return lambda wt, ell: wt * k >= ell * N


def droop(N, k):
    # strict Droop quota: weight > ell * N / (k+1)
    return lambda wt, ell: wt * (k + 1) > ell * N


def guarantee_quota(N, k):
    """Exact integer condition under which a bloc of weight wt can force ell
    seats against any opposing votes, ties adversarial (see theorems.py T1)."""
    def ok(wt, ell):
        return (k - ell + 1) * ((wt * k) // ell) > (N - wt) * k
    return ok


def violates_EJR(A, w, k, m, W, quota):
    for G, ell, _ in cohesive_groups(A, w, k, m, quota):
        if all(utility(A[i], W) < ell for i in G):
            return (G, ell)
    return None


def violates_PJR(A, w, k, m, W, quota):
    for G, ell, _ in cohesive_groups(A, w, k, m, quota):
        union = frozenset.union(*(A[i] for i in G))
        if len(union & W) < ell:
            return (G, ell)
    return None


def violates_JR(A, w, k, m, W, quota):
    for G, ell, _ in cohesive_groups(A, w, k, m, quota):
        if ell == 1 and all(utility(A[i], W) == 0 for i in G):
            return (G, 1)
    return None


# ---------------------------------------------------------------- game
class Game:
    def __init__(self, w, k, m, A):
        self.w, self.k, self.m = tuple(w), k, m
        self.A = [frozenset(a) for a in A]
        self.n = len(w)
        self.N = sum(w)
        self.strats = [compositions(k * wi, m) for wi in w]

    def outcome(self, profile):
        tot = (0,) * self.m
        for s in profile:
            tot = add(tot, s)
        return winners(tot, self.k)

    def is_nash(self, profile):
        tot = (0,) * self.m
        for s in profile:
            tot = add(tot, s)
        W = winners(tot, self.k)
        for i in range(self.n):
            base = sub(tot, profile[i])
            u = utility(self.A[i], W)
            for s in self.strats[i]:
                if utility(self.A[i], winners(add(base, s), self.k)) > u:
                    return False
        return True

    def strong_deviation(self, profile):
        """Return (coalition, new_coalition_total) if some coalition can
        deviate so every member is strictly better off, else None.
        Votes are fungible inside a coalition, so the coalition's options are
        exactly the compositions of its pooled budget."""
        tot = (0,) * self.m
        for s in profile:
            tot = add(tot, s)
        W = winners(tot, self.k)
        u = [utility(a, W) for a in self.A]
        for r in range(1, self.n + 1):
            for T in combinations(range(self.n), r):
                ctot = (0,) * self.m
                for i in T:
                    ctot = add(ctot, profile[i])
                base = sub(tot, ctot)
                budget = self.k * sum(self.w[i] for i in T)
                for s in compositions(budget, self.m):
                    W2 = winners(add(base, s), self.k)
                    if all(utility(self.A[i], W2) > u[i] for i in T):
                        return T, s
        return None

    def profiles(self):
        return product(*self.strats)
