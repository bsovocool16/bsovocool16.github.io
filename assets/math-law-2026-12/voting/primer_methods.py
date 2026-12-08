"""Running example for the primer + searches for separating examples.
Uses abcvoting (Lackner et al.) for rules and axiom checks."""
import random, sys
from abcvoting.preferences import Profile
from abcvoting import abcrules, properties

RULES = ["av", "sav", "cc", "pav", "seqphragmen", "equal-shares"]
NAMES = "a1 a2 a3 b1 b2 b3 c1".split()

def run(profile, k, label):
    print(f"== {label} (k={k})")
    for r in RULES:
        com = abcrules.compute(r, profile, k, resolute=True)[0]
        props = {p: properties.check(p, profile, com) for p in ("jr", "pjr", "ejr")}
        print(f"  {r:13s} {[NAMES[c] if len(NAMES)>c else c for c in sorted(com)]}  JR={props['jr']} PJR={props['pjr']} EJR={props['ejr']}")

if __name__ == "__main__":
    p = Profile(7, cand_names=NAMES)
    # 7 A-holders approve a1,a2,a3 ; 4 B-holders approve b1,b2,b3 ; 1 C-holder approves c1
    p.add_voters([{0,1,2}]*7 + [{3,4,5}]*4 + [{6}])
    run(p, 3, "running example: 7 A, 4 B, 1 C")

if __name__ == "__main__":
    q = Profile(5, cand_names="x y w z u".split())
    q.add_voters([{0,1,2}]*4 + [{3}] + [{4}])
    NAMES[:] = "x y w z u".split()
    run(q, 3, "example 2: 4 X-holders approve x,y,w; one approves z; one approves u")
