"""T2: sincere equal-split cumulative voting fails JR (random search, exact
fractions).  T3': a coordination-failure Nash equilibrium that violates JR
even when ties are broken in the deviator's favour (so it is not a
tie-breaking artefact)."""
import sys, random, json
from fractions import Fraction
from itertools import combinations
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from cvgame import Game, compositions, add, sub, violates_JR, hare, utility
from t2_equilibria import equal_split_outcome, fmt

def winners_pref(tot, k, favour):
    order = sorted(range(len(tot)), key=lambda c: (-tot[c], 0 if c in favour else 1, c))
    return frozenset(order[:k])

def robust_nash(g, prof):
    tot = (0,)*g.m
    for s in prof: tot = add(tot, s)
    for i in range(g.n):
        Wcur = winners_pref(tot, g.k, frozenset())   # status quo: neutral (index) ties
        u = utility(g.A[i], Wcur)
        base = sub(tot, prof[i])
        for s in g.strats[i]:
            if utility(g.A[i], winners_pref(add(base, s), g.k, g.A[i])) > u:
                return False
    return True

if __name__ == "__main__":
    random.seed(1)
    # T2
    t2 = None
    for trial in range(200000):
        m = random.randint(3, 5); k = random.randint(2, 3); n = random.randint(3, 7)
        w = [1]*n
        A = [frozenset(random.sample(range(m), random.randint(1, m))) for _ in range(n)]
        W = equal_split_outcome(w, k, m, A)
        v = violates_JR(A, w, k, m, W, hare(n, k))
        if v:
            if t2 is None or (n, m) < (t2['n'], t2['m']):
                t2 = dict(n=n, m=m, seats=k, approvals=fmt(A), winners=sorted("abcde"[c] for c in W), group=list(v[0]))
    print("T2", json.dumps(t2))

    # T3'
    t3 = None
    for trial in range(3000):
        m = 3; k = 2; n = random.randint(3, 4); w = [1]*n
        A = [frozenset(random.sample(range(m), random.randint(1, 2))) for _ in range(n)]
        g = Game(w, k, m, A)
        for prof in g.profiles():
            W = winners_pref(tuple(map(sum, zip(*prof))), k, frozenset())
            v = violates_JR(A, w, k, m, W, hare(n, k))
            if v and robust_nash(g, prof):
                t3 = dict(shares=w, seats=k, approvals=fmt(A), votes=[list(s) for s in prof],
                          totals=list(map(sum, zip(*prof))), winners=sorted("abc"[c] for c in W), group=list(v[0]))
                break
        if t3: break
    print("T3robust", json.dumps(t3))
