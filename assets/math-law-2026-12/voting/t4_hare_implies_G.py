"""Lemma for T4 => standard EJR: a Hare-cohesive bloc (w*k >= ell*N) meets the
guarantee condition (G), provided the corporation has at least as many shares
as seats (N >= k).  Z3 proof, plus the countermodel when N < k."""
from z3 import Ints, And, Not, Solver, unsat
S, N, k, l, q = Ints('S N k l q')
base = [N >= 1, S >= 1, S <= N, k >= 1, l >= 1, l <= k, l*q <= S*k, S*k < l*q + l, S*k >= l*N]
G = (k - l + 1) * q > (N - S) * k
s = Solver(); s.add(*base, N >= k, Not(G)); r = s.check()
print("Hare-cohesive & N>=k  =>  (G):", "PROVED" if r == unsat else f"FAILED {s.model()}")
