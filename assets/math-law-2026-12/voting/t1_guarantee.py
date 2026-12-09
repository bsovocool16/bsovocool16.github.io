"""T1. Exact seat guarantee of a voting bloc under cumulative voting.

Claim: a bloc of S shares out of N, k seats, ties broken against the bloc,
can force >= ell of its candidates onto the board against ANY votes of the
other N-S shares  iff   (k-ell+1) * floor(S*k/ell) > (N-S)*k.          (G)

Moreover (G) is sandwiched by the Droop quota:
    (G)  =>  S*(k+1) > ell*N                                            (D1)
    S*(k+1) > ell*N + (ell-1)*(k-ell+1)/k   =>  (G)                     (D2)
so for ell = 1 (one director) (G) is exactly the Droop condition S > N/(k+1).

Checks:
 (a) brute-force game solution for every N<=7, k<=3 (bloc moves first,
     opponents respond with full knowledge; this is the max-min value).
 (b) Z3 proofs of (D1) and (D2) for all integers.
 (c) exhaustive check of (D1),(D2) for N<=300, k<=12 as a cross-check.
"""
import sys
from z3 import Ints, And, Implies, Not, Solver, unsat, ToReal, Real
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from cvgame import compositions


def bloc_value(S, N, k):
    """Max seats the bloc can guarantee. Bloc owns k candidates, opponents
    own k candidates (voting for a bloc candidate never helps opponents).
    Ties are broken against the bloc."""
    best = 0
    for b in compositions(S * k, k):
        worst = k
        for o in compositions((N - S) * k, k):
            cand = [(v, 0) for v in b] + [(v, 1) for v in o]   # 1 = opponent wins ties
            cand.sort(key=lambda t: (-t[0], -t[1]))
            seats = sum(1 for v, side in cand[:k] if side == 0)
            worst = min(worst, seats)
            if worst <= best:
                break
        best = max(best, worst)
    return best


def G(S, N, k, ell):
    return (k - ell + 1) * ((S * k) // ell) > (N - S) * k


def part_a():
    bad = 0
    cases = 0
    for N in range(1, 8):
        for k in range(1, 4):
            for S in range(0, N + 1):
                v = bloc_value(S, N, k)
                for ell in range(1, k + 1):
                    cases += 1
                    if (v >= ell) != G(S, N, k, ell):
                        bad += 1
                        print("MISMATCH", N, k, S, ell, v)
    print(f"(a) brute-force game vs formula (G): {cases} cases, {bad} mismatches")
    return bad == 0


def part_b():
    S, N, k, l, q = Ints('S N k l q')
    # q = floor(S*k/l) encoded by  l*q <= S*k < l*q + l
    floor_q = And(l * q <= S * k, S * k < l * q + l)
    dom = And(N >= 1, S >= 0, S <= N, k >= 1, l >= 1, l <= k)
    Gc = (k - l + 1) * q > (N - S) * k
    ok = True
    s = Solver()
    s.add(dom, floor_q, Gc, Not(S * (k + 1) > l * N))
    r1 = s.check()
    print("(b) Z3 (G) => Droop:", "PROVED" if r1 == unsat else f"result {r1}")
    ok &= r1 == unsat
    s = Solver()
    # D2 multiplied through by k:  k*S*(k+1) > k*l*N + (l-1)*(k-l+1)
    s.add(dom, floor_q, k * S * (k + 1) > k * l * N + (l - 1) * (k - l + 1), Not(Gc))
    r2 = s.check()
    print("(b) Z3 Droop+slack => (G):", "PROVED" if r2 == unsat else f"result {r2}")
    ok &= r2 == unsat
    return ok


def part_c():
    bad = 0
    for N in range(1, 301):
        for k in range(1, 13):
            for ell in range(1, k + 1):
                for S in range(N + 1):
                    g = G(S, N, k, ell)
                    if g and not S * (k + 1) > ell * N:
                        bad += 1
                    if k * S * (k + 1) > k * ell * N + (ell - 1) * (k - ell + 1) and not g:
                        bad += 1
                    if ell == 1 and g != (S * (k + 1) > N):
                        bad += 1
    print(f"(c) exhaustive N<=300, k<=12: {bad} failures")
    return bad == 0


if __name__ == "__main__":
    a = part_a(); b = part_b(); c = part_c()
    print("T1 ALL OK" if (a and b and c) else "T1 FAILED")
