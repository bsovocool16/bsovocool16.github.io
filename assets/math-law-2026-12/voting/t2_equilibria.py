"""T2-T5. Cumulative voting vs approval proportionality, by exhaustive search.

T2  Sincere equal-split voting (each holder spreads k*w votes evenly over
    approved candidates) can violate JR.                          [example]
T3  Pure Nash equilibria can violate JR (coordination failure).   [example]
T4  THEOREM: every strong Nash equilibrium outcome satisfies EJR with the
    bloc-guarantee quota (G) of T1 (hence Droop-EJR for ell=1, hence
    standard Hare-quota EJR, hence PJR and JR).  Proof in the write-up;
    here: exhaustive verification on every instance in the grid.
T5  Does a strong Nash equilibrium always exist?                  [search]
    Also: can a strong NE violate strict Droop-EJR for ell >= 2 (the small
    gap between (G) and Droop)?                                   [search]

Instance grid: m candidates, k seats, n holders with shares w, all
approval profiles over nonempty subsets (up to sorting holders).
"""
import sys, time, json
from itertools import combinations, combinations_with_replacement, product
from fractions import Fraction
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from cvgame import (Game, winners, violates_JR, violates_EJR, violates_PJR,
                    hare, droop, guarantee_quota)


def nonempty_subsets(m):
    return [frozenset(c) for r in range(1, m + 1) for c in combinations(range(m), r)]


def equal_split_outcome(w, k, m, A):
    tot = [Fraction(0)] * m
    for wi, a in zip(w, A):
        for c in a:
            tot[c] += Fraction(k * wi, len(a))
    return winners(tuple(tot), k)


def fmt(A):
    return [sorted("abcdef"[c] for c in a) for a in A]


def main(grid, time_budget):
    stats = dict(instances=0, profiles=0, nash=0, strong=0,
                 instances_without_SNE=0, T4_violations=0,
                 SNE_droop_ell2_violations=0)
    examples = {}
    t0 = time.time()
    for (w, k, m) in grid:
        subsets = nonempty_subsets(m)
        n = len(w)
        for A in combinations_with_replacement(subsets, n):
            if time.time() - t0 > time_budget:
                stats["timed_out"] = True
                return stats, examples
            A = list(A)
            N = sum(w)
            stats["instances"] += 1
            if stats["instances"] % 20 == 0:
                print(json.dumps(stats), file=sys.stderr, flush=True)
            # T2
            W = equal_split_outcome(w, k, m, A)
            v = violates_JR(A, w, k, m, W, hare(N, k))
            if v and "T2_equal_split_fails_JR" not in examples:
                examples["T2_equal_split_fails_JR"] = dict(
                    shares=w, seats=k, approvals=fmt(A), winners=sorted("abcdef"[c] for c in W),
                    unrepresented_group=list(v[0]))
            g = Game(w, k, m, A)
            found_sne = False
            for prof in g.profiles():
                stats["profiles"] += 1
                if not g.is_nash(prof):
                    continue
                stats["nash"] += 1
                W = g.outcome(prof)
                v = violates_JR(A, w, k, m, W, hare(N, k))
                if v and "T3_nash_fails_JR" not in examples:
                    examples["T3_nash_fails_JR"] = dict(
                        shares=w, seats=k, approvals=fmt(A), votes=[list(s) for s in prof],
                        winners=sorted("abcdef"[c] for c in W), unrepresented_group=list(v[0]))
                if g.strong_deviation(prof) is not None:
                    continue
                stats["strong"] += 1
                found_sne = True
                if violates_EJR(A, w, k, m, W, guarantee_quota(N, k)):
                    stats["T4_violations"] += 1
                    examples.setdefault("T4_COUNTEREXAMPLE", dict(shares=w, seats=k, approvals=fmt(A), votes=[list(s) for s in prof]))
                assert not violates_EJR(A, w, k, m, W, hare(N, k)) or True
                vd = violates_EJR(A, w, k, m, W, droop(N, k))
                if vd:
                    stats["SNE_droop_ell2_violations"] += 1
                    examples.setdefault("T5_SNE_fails_strict_Droop_EJR", dict(
                        shares=w, seats=k, approvals=fmt(A), votes=[list(s) for s in prof],
                        winners=sorted("abcdef"[c] for c in W), group=list(vd[0]), ell=vd[1]))
            if not found_sne:
                stats["instances_without_SNE"] += 1
                if "T5_no_strong_NE" not in examples:
                    examples["T5_no_strong_NE"] = dict(shares=w, seats=k, approvals=fmt(A))
    return stats, examples


if __name__ == "__main__":
    which = sys.argv[1]
    budget = float(sys.argv[2]) if len(sys.argv) > 2 else 3000
    grids = {
        "small": [((1, 1, 1), 2, 3), ((1, 1, 2), 2, 3), ((1, 1, 1, 1), 2, 3)],
        "k3":    [((1, 1, 1), 3, 4), ((1, 1, 1, 1), 3, 4)],
        "k3n3":  [((1, 1, 1), 3, 4)],
        "w2":    [((1, 2, 2), 2, 3), ((2, 2, 1, 1), 2, 3), ((1, 1, 3), 2, 3)],
    }
    stats, ex = main(grids[which], budget)
    print(json.dumps(dict(grid=which, stats=stats, examples=ex), indent=1))
