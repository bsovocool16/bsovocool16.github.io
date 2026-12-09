"""T2 strict version and T3'' : robust NE in which every holder votes only
for candidates they approve, yet JR fails."""
import sys, random, json
from fractions import Fraction
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from cvgame import Game, violates_JR, hare, compositions
from t2_equilibria import fmt
from t2b_sincere_and_robust import robust_nash, winners_pref
from itertools import product

def strict_JR_violation_equal_split(w, k, m, A):
    tot = [Fraction(0)]*m
    for wi, a in zip(w, A):
        for c in a: tot[c] += Fraction(k*wi, len(a))
    order = sorted(range(m), key=lambda c: -tot[c])
    kth = tot[order[k-1]]
    W = frozenset(order[:k])
    # every candidate commonly approved by the unrepresented group must be strictly below kth
    v = violates_JR(A, w, k, m, W, hare(sum(w), k))
    if v and all(tot[c] < kth for c in frozenset.intersection(*(A[i] for i in v[0]))) and tot[order[k-1]] > tot[order[k]]:
        return W, v, tot
    return None

A = [frozenset({2,3,4}), frozenset({2,3,4}), frozenset({0}), frozenset({1})]
r = strict_JR_violation_equal_split([1]*4, 2, 5, A)
print("T2 handmade:", fmt(A), "winners", sorted("abcde"[c] for c in r[0]), "group", r[1], "tallies", [str(x) for x in r[2]])

random.seed(7)
for trial in range(4000):
    m = 3; k = 2; n = random.choice([3,4,5]); w=[1]*n
    A = [frozenset(random.sample(range(m), random.randint(1, 2))) for _ in range(n)]
    strats = [[s for s in compositions(k, m) if all(s[c]==0 or c in A[i] for c in range(m))] for i in range(n)]
    g = Game(w, k, m, A)
    hit = None
    for prof in product(*strats):
        tot = tuple(map(sum, zip(*prof)))
        W = winners_pref(tot, k, frozenset())
        v = violates_JR(A, w, k, m, W, hare(n, k))
        if v and robust_nash(g, prof):
            hit = dict(approvals=fmt(A), votes=[list(s) for s in prof], totals=list(tot), winners=sorted("abc"[c] for c in W), group=list(v[0])); break
    if hit:
        print("T3 approved-only:", json.dumps(hit)); break
else:
    print("T3 approved-only: none found in sample")
