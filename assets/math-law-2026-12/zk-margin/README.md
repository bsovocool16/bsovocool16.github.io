# Zero-knowledge proof of uncleared-swap margin compliance (demo)

A firm proves that, for one netting set, it computed initial margin under the CFTC
standardized table (17 CFR 23.154(c)) and that the collateral it holds, after the
standardized haircuts (17 CFR 23.156(a)(3)), covers that margin less the threshold
(23.154(a)(3)-(4)). The verifier learns only: a commitment to the trades, a
commitment to the collateral, the threshold, which reading of the currency haircut
was used, the initial margin, the haircut collateral value, and a compliance bit.
No trade or collateral item is revealed.

Files
- margin.circom: the circuit (16 trades, 8 collateral items per proof).
- reference.py: independent model written from the rule text with exact fractions.
- difftest.js: runs generated portfolios through both and compares every output,
  including the commitments, against a separate Poseidon implementation.
- scenarios.py / prove.js: builds five demo netting sets, proves, verifies, and
  tries tampered public figures.
- cheat/: two "lying prover" circuits with byte-identical constraints that try to
  under-report margin or over-report collateral. Both fail.
- setup/verification_key.json: the verifier key. The proving key is a demo-only
  setup made here; a real deployment would use a multi-party ceremony or a
  setup-free proof system.

Reproduce: npm install circom2 snarkjs circomlib circomlibjs; then
npx circom2 margin.circom --r1cs --wasm -o build; snarkjs setup (see setup/log.txt);
python3 reference.py 2000 1 cases.json && node difftest.js cases.json; python3 scenarios.py && node prove.js

Signed books
- signed/: extends this circuit so the book must carry signatures. Both counterparties
  sign each trade confirmation and a valuation statement covering the whole netting
  set; a custodian signs the collateral statement. Altered, dropped, re-marked, stale
  or self-signed books are rejected. See signed/README.md. Existing files unchanged.
