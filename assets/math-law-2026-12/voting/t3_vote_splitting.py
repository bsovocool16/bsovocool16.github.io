"""T3 (main example): allies split their votes, every holder votes only for
candidates they approve, the profile is a Nash equilibrium even with ties
broken in a deviator's favour, and a 1/3 bloc that commonly approves d gets
nobody.  Candidates a..f = 0..5, k = 3 seats, six one-share holders."""
import sys, json
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from cvgame import Game, violates_JR, violates_EJR, hare, droop, guarantee_quota
from t2b_sincere_and_robust import robust_nash, winners_pref
a,b,c,d,e,f = range(6)
A = [{d,e},{d,f},{a},{b},{c},{a,b,c}]
votes = [(0,0,0,0,3,0),(0,0,0,0,0,3),(3,0,0,0,0,0),(0,3,0,0,0,0),(0,0,3,0,0,0),(1,1,1,0,0,0)]
g = Game([1]*6, 3, 6, A)
tot = tuple(map(sum, zip(*votes)))
W = winners_pref(tot, 3, frozenset())
print("totals", dict(zip("abcdef", tot)), "winners", sorted("abcdef"[x] for x in W))
print("tie-robust Nash:", robust_nash(g, votes))
print("JR violation (Hare):", violates_JR(g.A, g.w, 3, 6, W, hare(6,3)))
print("Droop-EJR violation:", violates_EJR(g.A, g.w, 3, 6, W, droop(6,3)))
dev = g.strong_deviation(votes)
print("strong deviation:", dev)
