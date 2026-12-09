# More math in law (2026-12-09)

Bundle for https://bsovocool16.github.io/notes/more-math-in-law.html. claims.json has one record per claim. Lean: `cd lean && lean TaxNP.lean && lean EFXNash.lean` (Lean 4.26.0, core only). Python needs z3-solver. zk-margin needs node with circom2, snarkjs, circomlib, circomlibjs (see zk-margin/README.md and zk-margin/signed/README.md; the signed circuit's wasm is omitted, rebuild per that README).

Each line below is one claim, followed by how it was checked and the file that carries it. Tags: [Lean] compiled in Lean 4.26, no sorry, standard axioms only. [Z3] proved by the Z3 solver for all integers. [search] exhaustive or heuristic search, so evidence and not proof. [test] a prototype checked against a reference. [paper] an argument written out but not formalized. [reading] our reading of legal text, not checked against case law.

Claims are in claims.json, numbered as in the post.
