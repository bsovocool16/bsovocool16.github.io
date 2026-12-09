# Signed-book margin proof (MVP)

The original circuit (`../margin.circom`) proves the arithmetic: "for whatever book I
committed to, table-method IM and haircut collateral are these numbers." It cannot
tell whether that book is the real one. This version makes the prover use data the
other parties signed. A proof over an altered, incomplete, stale or self-signed book
cannot be produced, or is rejected by the verifier.

## What gets signed

| Record | Signed by | Message (Poseidon hash of) | What it stops |
|---|---|---|---|
| Trade confirmation, one per trade | dealer **and** counterparty | tag 1, netting set id, trade id (from issuer LEI + UTI), asset class, maturity date, notional, random nonce | changing any economic term of a trade; inventing a trade |
| Valuation statement, one per as-of date | dealer **and** counterparty | tag 2, netting set id, as-of date, a hash over all 16 slots (each slot = confirmation hash, replacement cost, live/empty) | dropping a trade, re-marking a valuation, reusing an old book |
| Custodial statement | custodian | tag 3, custodial account id, as-of date, a hash over all 8 positions + salt | inflating or inventing collateral |

Two design points worth knowing:

- **Per-trade signatures alone don't stop omission.** If only confirmations were signed,
  a dealer could leave out an inconvenient trade and every remaining trade would still
  check out (scenario T2). What closes that gap is the co-signed statement that covers
  the whole netting set on a date. That is essentially a 23.502 portfolio
  reconciliation, signed.
- **Replacement cost isn't a trade term.** It changes daily, so it lives in the
  valuation statement, not the confirmation. Residual maturity is no longer an input
  either: the circuit computes it as maturity date minus the public as-of date.

The tags keep a signature on one kind of record from being replayed as another.

## Design choice: signatures checked inside the proof

All 35 signatures (16 trades x 2 confirmations, 2 on the valuation statement, 1
custodial) are EdDSA over BabyJubJub with Poseidon messages, checked in the circuit
with circomlib's `EdDSAPoseidonVerifier`. The verifier sees the three public keys, the
as-of date, the netting set and account ids, the two statement hashes, and the
results. It sees no trade, valuation or position, and no individual signature.

The alternative is to have the parties sign the public commitments with ordinary keys
(Ed25519/ECDSA in an HSM) and have the verifier check those signatures outside the
proof. Tradeoff:

| | In-circuit (built here) | Verifier checks signatures on public commitments |
|---|---|---|
| Circuit size | 326k constraints (vs 28k), about 15 s to prove | unchanged, about 1.5 s |
| Keys | BabyJubJub keys, which today's HSMs and signing services don't support | standard keys and existing PKI |
| What signers sign | per-trade records, so confirmation can stay per trade | only whole-book commitments, since per-trade hashes would have to be published |
| Privacy | individual signatures and per-trade hashes stay private | the signed commitments are public; anyone can see who co-signed which book |
| Room to grow | could prove "signed by some key on an approved list" without naming the counterparty | signer identity always visible |

For a production pilot the out-of-circuit route is cheaper and fits existing key
infrastructure; the in-circuit route is what you want once the counterparty's identity
or per-trade confirmations need to stay private. Both need the same thing from the
verifier: a registry of whose key is whose.

## Results (`scenarios/results.json`)

Base for the tampers is A2, an honest book that fails the test. Each tamper is the
dealer changing data after the other side signed and feeding the prover the changed
data with the genuine signatures it holds.

| Scenario | If it went through, IM / collateral / compliant | Outcome |
|---|---|---|
| A1 honest, compliant | 90,322,784 / 74,500,000 / 1 | proves, verifies |
| A2 honest, under-collateralized | 90,322,784 / 21,250,000 / 0 | proves, verifies, compliant = 0 |
| T1 7y xccy notional 300m -> 30m | 84,827,088 / 21,250,000 / 0 | no proof: confirmation signatures fail |
| T2 drop the 5y IRS | 64,600,000 / 21,250,000 / **1** | no proof: valuation statement signature fails |
| T3 flip 18m swap RC +3.1m -> -3.1m | 71,000,000 / 21,250,000 / **1** | no proof: valuation statement signature fails |
| T4 dealer signs counterparty's confirmations with its own second key | (A2 figures) | no proof: counterparty confirmation fails |
| T4b same, and claims that key is the counterparty's | 90,322,784 / 21,250,000 / 0 | proof verifies, **rejected** because the key isn't the registered one |
| T5 cash 10m -> 30m after custodian signed | 90,322,784 / 41,250,000 / **1** | no proof: custodian signature fails |
| T6 yesterday's statement (before the 7y xccy was booked) presented as today's | 66,200,000 / 21,250,000 / **1** | no proof: valuation statement is dated 2026-12-07 |
| T7a the $1-trade loophole, counterparty never confirmed the $1 trade | 71,000,000 / 25,000,000 / **1** | no proof: counterparty confirmation fails |
| T7b same, counterparty did co-sign it | 71,000,000 / 25,000,000 / 1 | proves, verifies |

- For A1, A2, T4b and T7b the circuit's IM, collateral and compliance match the
  independent reference model (`../reference.py`) exactly.
- For A1, A2 and T7b, changing any of the 16 public values (IM -$1, collateral +$1,
  compliance bit, either statement hash, as-of date, netting set, account, counterparty
  key, custodian key, threshold, fx reading) makes the proof fail to verify.
- `raw_witness_check.js` shows the rejections come from the constraint system, not
  just asserts in the witness generator: it edits the 10y IRS notional directly in an
  honest witness; the edited witness fails the R1CS check and a proof made from it
  does not verify (`scenarios/raw_witness_check.log`).
- Prove about 15 s, verify about 10 ms, proof 805 bytes (4 cores, snarkjs/WASM).

## What this does not solve

- **Signatures attest to data, not substance.** T7b: if the counterparty co-signs the
  $1 trade, the 23.154(c) net-to-gross loophole still works. Same for any book both
  sides agree to misstate.
- **Key registry.** The proof binds three public keys. The verifier still has to know
  they belong to the dealer, the counterparty and a real custodian (T4b). That is an
  LEI-to-key directory problem, not a math one.
- **Valuations.** The counterparty co-signing a replacement cost is a stand-in for
  agreed daily marks. Disputed marks need a dispute path, and the as-of statement has
  to be fresh (the verifier checks the public as-of date).
- **Custodian scope.** The custodian vouches for positions, residual maturity and
  currency mismatch as it reports them, not for haircut categories it doesn't know.
- **Setup.** Phase 1 is the public PSE perpetual powers-of-tau (`ppot_0080_19.ptau`,
  2^19), a real multi-party ceremony. Phase 2 has one demo contribution made here,
  which is not safe for real use.
- **Demo keys** come from fixed seeds in `sign.js`; trade data is made up.

## Files

- `signed_margin.circom`: the circuit. `rules.circom`: the rate and haircut templates,
  copied unchanged from `../margin.circom`.
- `book/netting_set.json`: the netting set as CDM-style records (trade identifier with
  issuer LEI and UTI, asset class, termination date, notional, valuation) plus the
  custodial statement.
- `sign.js`: maps records to circuit fields, hashes and signs them as each party.
- `scenarios.js`: builds the honest and tampered packages. `prove.js`: proves,
  verifies, checks keys against `scenarios/registry.json`, and tries tampered public
  values. `raw_witness_check.js`: the constraint-level check above.
- `build/verification_key.json`, `build/signed_margin_js/`: verifier key and witness
  generator. The 173 MB proving key and 62 MB R1CS are not stored; rebuild them below.

## Reproduce

From `zk-margin/` (the parent folder), after `npm install`:

```
npx circom2 signed/signed_margin.circom --r1cs --wasm -l node_modules -l signed -o signed/build
curl -o ppot_0080_19.ptau https://pse-trusted-setup-ppot.s3.eu-central-1.amazonaws.com/pot28_0080/ppot_0080_19.ptau
npx snarkjs groth16 setup signed/build/signed_margin.r1cs ppot_0080_19.ptau signed/build/s0.zkey
npx snarkjs zkey contribute signed/build/s0.zkey signed/build/signed_margin.zkey --name=demo
npx snarkjs zkey export verificationkey signed/build/signed_margin.zkey signed/build/verification_key.json
node signed/scenarios.js && node signed/prove.js && node signed/raw_witness_check.js
```

`scenarios.js` draws fresh nonces and salts, so hashes change on each run; the
figures and outcomes don't. `node signed/prove.js --witness-only` runs the signature
checks without the proving key.
