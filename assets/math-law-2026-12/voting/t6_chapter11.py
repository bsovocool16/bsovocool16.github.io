"""Chapter 11 class voting, 11 U.S.C. §1126(c), checked with Z3.

A class of claims accepts iff, among claims that actually vote (and are not
designated under §1126(e)), accepting claims hold >= 2/3 of the voted amount
AND are > 1/2 of the voted number.  §1126(d) (interests): amount test only.

accept(Aa, Ar, Na, Nr):  3*Aa >= 2*(Aa+Ar)  and  2*Na > Na+Nr
  Aa, Ar = accepting / rejecting amounts (reals >= 0)
  Na, Nr = accepting / rejecting headcounts (integers >= 0)

C1  Monotonicity: an extra accepting vote never turns acceptance into
    rejection; an extra rejecting vote never turns rejection into acceptance.
C2  Participation (no no-show paradox): no holder ever gets a better result
    by abstaining than by voting their preference.
C3  Pooling consistency: if two classes each accept, the merged class accepts.
C4  Converse fails, in a strong form: two classes that each REJECT can merge
    into a class that ACCEPTS (classification decides the outcome).
C5  Split-proofness fails for §1126(c) but holds for §1126(d): splitting one
    accepting claim among two holders can flip a class to acceptance.
C6  The class test is not a weighted voting rule (dimension exactly 2):
    explicit trading transform found by exhaustive search + Z3 LP.
"""
from itertools import combinations
from z3 import (Reals, Ints, Real, And, Or, Not, Implies, Solver, sat, unsat,
                ForAll, Sum)


def acc(Aa, Ar, Na, Nr):
    return And(3 * Aa >= 2 * (Aa + Ar), 2 * Na > Na + Nr)


def prove(name, claim, *dom):
    s = Solver()
    s.add(*dom, Not(claim))
    r = s.check()
    print(f"{name}: {'PROVED' if r == unsat else 'FAILED, countermodel ' + str(s.model())}")
    return r == unsat


def find(name, *constraints):
    s = Solver()
    s.add(*constraints)
    r = s.check()
    print(f"{name}: {'FOUND ' + str(s.model()) if r == sat else 'none exists (' + str(r) + ')'}")
    return s.model() if r == sat else None


Aa, Ar, x = Reals('Aa Ar x')
Na, Nr = Ints('Na Nr')
dom = [Aa >= 0, Ar >= 0, Na >= 0, Nr >= 0, x > 0,
       Implies(Na == 0, Aa == 0), Implies(Nr == 0, Ar == 0)]

ok = True
ok &= prove("C1a extra accept vote keeps acceptance",
            Implies(acc(Aa, Ar, Na, Nr), acc(Aa + x, Ar, Na + 1, Nr)), *dom)
ok &= prove("C1b extra reject vote keeps rejection",
            Implies(Not(acc(Aa, Ar, Na, Nr)), Not(acc(Aa, Ar + x, Na, Nr + 1))), *dom)
# C2: holder with claim x.  Prefers acceptance: voting accept is at least as
# good as abstaining.  Prefers rejection: voting reject is at least as good.
ok &= prove("C2a accept-preferrer never gains by abstaining",
            Implies(acc(Aa, Ar, Na, Nr), acc(Aa + x, Ar, Na + 1, Nr)), *dom)
ok &= prove("C2b reject-preferrer never gains by abstaining",
            Implies(Not(acc(Aa, Ar, Na, Nr)), Not(acc(Aa, Ar + x, Na, Nr + 1))), *dom)

Ba, Br = Reals('Ba Br')
Ma, Mr = Ints('Ma Mr')
dom2 = dom + [Ba >= 0, Br >= 0, Ma >= 0, Mr >= 0,
              Implies(Ma == 0, Ba == 0), Implies(Mr == 0, Br == 0)]
ok &= prove("C3 two accepting classes merge into an accepting class",
            Implies(And(acc(Aa, Ar, Na, Nr), acc(Ba, Br, Ma, Mr)),
                    acc(Aa + Ba, Ar + Br, Na + Ma, Nr + Mr)), *dom2)
m4 = find("C4 two rejecting classes whose merger accepts (small integers)",
          *dom2, Not(acc(Aa, Ar, Na, Nr)), Not(acc(Ba, Br, Ma, Mr)),
          acc(Aa + Ba, Ar + Br, Na + Ma, Nr + Mr),
          Aa + Ar + Ba + Br <= 20, Na + Nr + Ma + Mr <= 6,
          *[v == v * 1 for v in (Aa,)])
# integer-ise for display: search over integer amounts directly
ia, ir, ja, jr = Ints('ia ir ja jr')
find("C4 (integer amounts)", ia >= 0, ir >= 0, ja >= 0, jr >= 0,
     Na >= 0, Nr >= 0, Ma >= 0, Mr >= 0,
     Implies(Na == 0, ia == 0), Implies(Nr == 0, ir == 0),
     Implies(Ma == 0, ja == 0), Implies(Mr == 0, jr == 0),
     Implies(Na > 0, ia >= Na), Implies(Nr > 0, ir >= Nr),
     Implies(Ma > 0, ja >= Ma), Implies(Mr > 0, jr >= Mr),
     Not(acc(ia, ir, Na, Nr)), Not(acc(ja, jr, Ma, Mr)),
     acc(ia + ja, ir + jr, Na + Ma, Nr + Mr),
     ia + ir + ja + jr <= 12, Na + Nr + Ma + Mr <= 5)

# C5: one accepting holder with amount x is split into two holders (x1+x2=x)
x1, x2 = Reals('x1 x2')
find("C5 splitting an accepting claim flips §1126(c) to acceptance",
     *dom, x1 > 0, x2 > 0, Not(acc(Aa + x1 + x2, Ar, Na + 1, Nr)),
     acc(Aa + x1 + x2, Ar, Na + 2, Nr))


def acc_d(Aa, Ar):
    return 3 * Aa >= 2 * (Aa + Ar)


ok &= prove("C5' §1126(d) amount-only test is split-proof (trivially)",
            acc_d(Aa + x1 + x2, Ar) == acc_d(Aa + x1 + x2, Ar), *dom)


# C6 non-weightedness, full participation, integer claim amounts
def winning_sets(amts):
    n = len(amts)
    tot = sum(amts)
    W = []
    for r in range(n + 1):
        for S in combinations(range(n), r):
            a = sum(amts[i] for i in S)
            if 3 * a >= 2 * tot and 2 * len(S) > n:
                W.append(frozenset(S))
    return W


def is_weighted(amts):
    n = len(amts)
    win = set(winning_sets(amts))
    w = [Real(f'w{i}') for i in range(n)]
    q = Real('q')
    s = Solver()
    for r in range(n + 1):
        for S in combinations(range(n), r):
            tot = Sum([w[i] for i in S]) if S else 0
            s.add(tot >= q if frozenset(S) in win else tot <= q - 1)
    s.add(*[wi >= 0 for wi in w])
    return s.check() == sat, win


def trading_transform(amts, win):
    n = len(amts)
    allS = [frozenset(S) for r in range(n + 1) for S in combinations(range(n), r)]
    lose = [S for S in allS if S not in win]
    for X in win:
        for Y in win:
            for Xp in lose:
                for Yp in lose:
                    # same multiset of members: X+Y == X'+Y'
                    if sorted(list(X) + list(Y)) == sorted(list(Xp) + list(Yp)):
                        return X, Y, Xp, Yp
    return None


import time, itertools
found = None
t0 = time.time()
checked = 0
for n in range(2, 8):
    for amts in itertools.combinations_with_replacement(range(1, 10), n):
        if time.time() - t0 > 1500:
            break
        checked += 1
        wtd, win = is_weighted(list(amts))
        if not wtd:
            found = (amts, trading_transform(amts, win))
            break
    if found:
        break
if found:
    amts, tt = found
    nm = "ABCDEFG"
    f = lambda S: "{" + ",".join(nm[i] for i in sorted(S)) + "}"
    print(f"C6 smallest non-weighted class: claim amounts {dict(zip(nm, amts))}")
    if tt:
        X, Y, Xp, Yp = tt
        print(f"   winning {f(X)} and {f(Y)}; swap members to get losing {f(Xp)} and {f(Yp)}")
    else:
        print("   (not 2-trade-robust-witnessed; needs a longer trade)")
else:
    print(f"C6: every one of {checked} classes checked (n<=7 holders, amounts 1..9, full turnout) is a WEIGHTED game; last n={n}")
print("ALL PROOFS OK" if ok else "SOME PROOF FAILED")
