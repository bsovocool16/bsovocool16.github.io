"""Search for a tie-robust Nash equilibrium of cumulative voting in which
every holder votes only for approved candidates, yet JR fails."""
import sys, random, json
from itertools import product
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from cvgame import Game, violates_JR, hare, compositions
from t2_equilibria import fmt
from t2b_sincere_and_robust import robust_nash, winners_pref
random.seed(int(sys.argv[1]))
m, k = int(sys.argv[2]), int(sys.argv[3])
for trial in range(int(sys.argv[4])):
    n = random.choice([4,5,6]); w=[1]*n
    A = [frozenset(random.sample(range(m), random.randint(1, 2))) for _ in range(n)]
    strats = [[s for s in compositions(k, m) if all(s[c]==0 or c in A[i] for c in range(m))] for i in range(n)]
    g = Game(w, k, m, A)
    for prof in product(*strats):
        tot = tuple(map(sum, zip(*prof)))
        W = winners_pref(tot, k, frozenset())
        v = violates_JR(A, w, k, m, W, hare(n, k))
        if v and robust_nash(g, prof):
            print(json.dumps(dict(approvals=fmt(A), votes=[list(s) for s in prof], totals=list(tot), winners=sorted("abcdef"[c] for c in W), group=list(v[0])))); sys.exit()
print("none")
