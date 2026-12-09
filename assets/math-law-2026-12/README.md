# Four results from pointing recent math at law (2026-12-08)

Bundle for https://bsovocool16.github.io/notes/recent-math-meets-law.html. claims.json has one record per claim. Lean: `cd lean && lean TaxNP.lean && lean EFXNash.lean` (Lean 4.26.0, core only). Python needs z3-solver. zk-margin needs node with circom2, snarkjs, circomlib, circomlibjs (see zk-margin/README.md and zk-margin/signed/README.md; the signed circuit's wasm is omitted, rebuild per that README).

Each line below is one claim, followed by how it was checked and the file that carries it. Tags: [Lean] compiled in Lean 4.26, no sorry, standard axioms only. [Z3] proved by the Z3 solver for all integers. [search] exhaustive or heuristic search, so evidence and not proof. [test] a prototype checked against a reference. [paper] an argument written out but not formalized. [reading] our reading of legal text, not checked against case law.

## A. Margin compliance in zero knowledge
1. A Groth16 circuit proves that 17 CFR 23.154(c) table initial margin and the 23.156(a)(3) haircuts were computed and covered, net of the threshold. It reveals only commitments, the initial margin, the haircut collateral value and a pass/fail bit. Proofs are under 1 KB and verify in about 15 ms. [test] zk-margin/margin.circom
2. The circuit matched an independent exact-fraction model on all outputs for 20,000 netting sets. It rejected all 35 tampered public figures, and both lying provers failed. [test] reference.py, difftest.js, cheat/
3. Signed-book version: both counterparties sign every trade confirmation and a whole-book valuation statement for the as-of date, and the custodian signs the collateral statement. All 35 EdDSA signatures are checked inside the proof (326k constraints, about 15 s to prove, 10 ms to verify, 805-byte proof). Starting from an honest failing book, every tamper that would flip it to PASS fails to prove: a dropped trade, a re-marked valuation, inflated cash, yesterday's statement, an altered notional, a forged counterparty signature. [test] zk-margin/signed/
4. Proving forces three readings into the open. Is the 8% FX add-on applied once or twice (a public bit; $1.2M on $15M of Bunds)? Which bucket gets exactly 2 or exactly 5 years? Is negative net replacement cost floored at 0? [reading]
5. The proof certifies the rule's defects too. One $1 trade cuts required initial margin from $177.5M to $71M and turns FAIL into PASS. [test]
6. Per-trade signatures alone don't stop a dealer leaving a trade out. What does is the co-signed whole-book statement, in effect a signed 23.502 portfolio reconciliation. Remaining limits: signatures attest to data, not substance, so a co-signed $1 trade still proves (claim 5). A self-signed book under a fake counterparty key also proves, so verifiers need a key-to-LEI registry. Scope is 16 trades, 8 collateral items, and the table method only (not SIMM). Setup is phase 1 from the public PSE powers of tau plus a single demo phase-2 contribution. [test] zk-margin/signed/scenarios/results.json

## B. Year-end straddle planning
Model: a corporation chooses which gain positions to close at year end. Under §1092(a)(1)(A), a loss leg counts only to the extent it exceeds the open gain in its offsetting positions. The corporation has an expiring carryover C (§1212(a)(1)(B), §1211(a)). A plan is CLEAN if net recognized capital gain equals C exactly. [n1]
7. CLEAN-PLAN is weakly NP-hard with no straddles (Subset Sum). [Lean] TaxNP.ss_correct
8. CLEAN-PLAN is strongly NP-hard because of §1092 (reduction from Clique). Each vertex is a long with gain B = |E|+K+1, each edge is a $1 loss leg offsetting both endpoints, and C = Bk − K with K = k(k−1)/2. [Lean] TaxNP.reduce_correct, TaxNP.clique_correct
9. Drop the exact target (just minimize gain), and net recognized gain is submodular in the set of positions closed, so minimizing it takes polynomial time. [Lean] TaxNP.net_submodular for submodularity. The step to polynomial time cites known algorithms and isn't formalized.
10. Optimal uncapped plans are closed under union and intersection, so a smallest and a largest optimal plan exist. [Lean] TaxNP.minimizers_lattice
11. Items 7 to 10 hold whether one dollar of open gain can defer several losses or only one. [search] check.py: 1,200 random graphs, all 7,605 (graph, k) pairs on 5 or fewer vertices
12. So hardness comes from the straddle graph plus a hard target (an expiring carryover, the §1211(b) $3,000 cap, bracket edges), not from §1092 alone. [paper]
13. Not modeled: identified and mixed straddles, wash sales and short sales, §263(g). [reading]

## C. Cumulative voting and Chapter 11 class voting
Model: N shares, k seats, §214 cumulative voting, approval utility, and share-weighted JR, PJR and EJR. [n2, n3]
14. A bloc of S shares guarantees ℓ seats, with ties broken against it, iff (k−ℓ+1)·⌊Sk/ℓ⌋ > (N−S)·k. This equals Droop (S > ℓN/(k+1)) up to less than one share. [Z3] + [search] N ≤ 300, k ≤ 12. t1_guarantee.py
15. Every strong Nash equilibrium of cumulative voting satisfies EJR, and so PJR and JR. [paper] + [search] 0 violations in 2.37M strong equilibria. t2_equilibria.py
16. Sincere (equal-split) cumulative voting can fail JR: 4 holders, 2 seats. [search] t2c.py
17. A Nash equilibrium can fail JR even when everyone votes only for approved candidates and ties are broken either way: 6 holders, 3 seats. [search] t3_vote_splitting.py
18. Open: does a strong equilibrium always exist? (Every one of 1,436 searched elections had one.)
19. §141(k)(2) is applied per director, so a bloc can block removal of more directors than it could elect. Example: 150 of 600 shares, 5 seats, guarantees 1 seat and protects 2. [reading]
20. §1126(c) (⅔ of amount and more than ½ of number, among votes cast) is monotone, has no no-show paradox, and is closed under merging accepting classes. [Z3] t6_chapter11.py
21. Two rejecting classes can merge into an accepting one: {yes 3, no 1} + {two yes totaling 3, no 2} accepts at 6/9 and 3/5. [Z3]
22. Splitting one claim can flip a class to accept. The amount-only §1126(d) test can't be gamed this way. [Z3]
23. §1126(c) is not a weighted voting game. Claims {1,1,1,1,3,3,5} are a witness, and 7 creditors is the minimum among claims 1–9. [search]

## D. Fair division: Nash welfare, then EFX
Model: additive goods, n parties, complete allocations. NW is the geometric mean of the parties' values.
24. Known: max-NW is EF1 and Pareto optimal (Caragiannis et al. 2016). It is EFX when values take two levels (Amanatidis et al. 2021).
25. Known (2026): EFX can fail for submodular values (3×8). For additive values it holds with 4 parties and up to 9 items (open from 10). EFX and Pareto optimality can be incompatible for additive values (4 parties, 8 items). EFX fails for additive chores.
26. For n = 2, every allocation X has a complete EFX allocation with NW product ≥ ½·product(X). So EFX keeps ≥ 1/√2 ≈ 0.707 of max NW, and the bound is tight: a family of instances approaches it, and in one 4-item instance every EFX split has at most 0.502 of the max product. This uses strong EFX (EFX₀, with zero-valued items counted). Possibly folklore. [Lean] EFXNash.two_party_efx_half_nash, EFXNash.tight_instance
27. Same question for more parties, unproved. The worst Nash-product ratios found are ½ for 2 parties (claim 26), 0.251 for 3 (5 items, NW kept 0.631) and ¼ for 4 (NW kept 0.707, 6–9 items). Every 4-party worst case was the 3-party one plus a bystander holding one item. So the data read ½, about ¼, ¼. Whether 4 or more parties can do worse than ¼ is open, and local search may simply miss harder structures. For comparison, if a few items may be left out, an EFX split keeping half of max NW always exists (Caragiannis, Gravin and Huang 2019). [search] efx/nashprice.py, heuristic, about 1 h of random-restart and seeded runs
28. No additive EFX counterexample was found. The exact search re-proved 3×≤7 and stalled at 4×8 (6,300+ cuts). The 4×10 local search's best margin was 1.4%. Nothing new. [search] efx/smt_cegar.py, efx/hunt.py
