// Builds honest and tampered signed packages.
// Honest: every record signed by the right party over the true data.
// Tampered: the dealer changes data AFTER the other parties signed, and feeds the
// prover the changed data together with the genuine signatures it holds (matched to
// each surviving trade by its confirmation hash). Each tamper, if it went through,
// would turn the under-collateralized book (A2) into a "compliant" one.
const fs = require("fs");
const { tools, build, stringify } = require("./sign");
const clone = (x) => JSON.parse(JSON.stringify(x, (_, v) => typeof v === "bigint" ? "BI:" + v : v), (_, v) => typeof v === "string" && v.startsWith("BI:") ? BigInt(v.slice(3)) : v);

(async () => {
  const T = await tools();
  const keys = { dealer: T.key("dealer"), cpty: T.key("counterparty"), cust: T.key("custodian") };
  const mallory = T.key("dealer's second key, posing as counterparty");
  const good = JSON.parse(fs.readFileSync(__dirname + "/book/netting_set.json"));
  fs.mkdirSync(__dirname + "/scenarios", { recursive: true });
  const out = {};
  const save = (name, pkg, expect, why) => {
    fs.writeFileSync(`${__dirname}/scenarios/${name}.input.json`, stringify(pkg.input));
    out[name] = { expect, why, reference: pkg.reference };
  };

  // A1: the original compliant book, all three parties sign.
  save("A1_honest_compliant", build(T, good, { keys }), "prove", "all records signed by the right parties; collateral covers IM less threshold");

  // A2: same trades, thinner collateral. Signatures make data trustworthy, not compliant.
  const thin = clone(good);
  thin.custody.positions = [
    { type: "Cash", residualMaturityDays: 0, currencyMismatch: false, marketValue: 10000000 },
    { type: "EquitySP1500", residualMaturityDays: 0, currencyMismatch: false, marketValue: 15000000 }];
  const honest = build(T, thin, { keys });   // fixes nonces/salt on `thin`
  save("A2_honest_undercollateralized", honest, "prove", "signed and honest, so it proves, with compliant = 0");

  // Dealer edits data after signing and reuses the genuine signatures.
  const tamper = (name, edit, why, signed = honest) => {
    const b = clone(thin); edit(b);
    const p = build(T, b, { keys });
    const byHash = new Map(signed.hashes.confs.map((h, i) => [h.toString(), i]));
    for (let i = 0; i < p.input.active.length; i++) {
      const j = byHash.has(p.hashes.confs[i].toString()) ? byHash.get(p.hashes.confs[i].toString()) : i;
      p.input.dealerConfSig[i] = signed.input.dealerConfSig[j];
      p.input.cptyConfSig[i] = signed.input.cptyConfSig[j];
    }
    for (const k of ["dealerValSig", "cptyValSig", "custSig"]) p.input[k] = signed.input[k];
    save(name, p, "fail", why);
  };
  tamper("T1_altered_notional", (b) => b.trades[6].economicTerms.notional.amount = 30000000,
    "7y cross-currency swap notional 300m -> 30m after confirmation; both confirmation signatures stop matching");
  tamper("T2_dropped_trade", (b) => b.trades.splice(2, 1),
    "5y IRS removed from the book; each remaining trade still has valid confirmations, but the co-signed valuation statement covers every slot");
  tamper("T3_remarked_valuation", (b) => b.trades[1].valuation.replacementCost = -3100000,
    "18m swap replacement cost +3.1m -> -3.1m, which shrinks the net-to-gross ratio; valuation statement stops matching");
  tamper("T5_inflated_collateral", (b) => b.custody.positions[0].marketValue = 30000000,
    "cash 10m -> 30m after the custodian signed; custodian signature stops matching");

  // T4: dealer signs the counterparty's confirmations with its own second key.
  { const p = build(T, thin, { keys, cptyConfSigner: mallory });
    save("T4_forged_counterparty_signature", p, "fail", "confirmations signed by a key other than the counterparty's public key"); }
  // T4b: same, and the dealer also claims its second key IS the counterparty's.
  { const p = build(T, thin, { keys: { ...keys, cpty: mallory } });
    save("T4b_self_signed_book", p, "prove-but-key-check-fails", "the proof is valid, but cptyKey is not the counterparty's registered key, so the verifier rejects it"); }

  // T6: yesterday's book (before the 7y cross-currency swap was traded), genuinely
  // signed for 2026-12-07, presented as the book for 2026-12-08.
  { const y = clone(thin); y.asOfDate = "2026-12-07"; y.trades.splice(6, 1);
    const p = build(T, y, { keys }); p.input.asOfDay = honest.input.asOfDay;
    const ref = clone(thin); ref.trades.splice(6, 1);
    p.reference = build(T, ref, { keys }).reference;
    save("T6_stale_statement", p, "fail", "yesterday's signed statement, before the 7y cross-currency swap was booked, presented as today's"); }

  // T7: the $1-trade loophole from ../scenarios 3b, now needing the counterparty's signature.
  { const lo = clone(good); lo.trades.forEach((t) => t.valuation.replacementCost = -Math.abs(t.valuation.replacementCost));
    lo.custody.positions = [{ type: "Cash", residualMaturityDays: 0, currencyMismatch: false, marketValue: 25000000 }];
    lo.trades.push({ tradeIdentifier: { issuer: "DEALERLEI000000000001", uti: "UTI-PENNY-0010" }, product: { assetClass: "InterestRate" }, economicTerms: { terminationDate: "2027-01-07", notional: { amount: 1, currency: "USD" } }, valuation: { replacementCost: 1 } });
    const both = build(T, lo, { keys });
    const p = { input: clone(both.input), reference: both.reference };
    p.input.cptyConfSig[9] = T.sign(keys.dealer, both.hashes.confs[9]);
    save("T7a_one_dollar_trade_unconfirmed", p, "fail", "the $1 trade carries only the dealer's own signature");
    save("T7b_one_dollar_trade_cosigned", both, "prove", "if the counterparty does co-sign the $1 trade, the loophole still works: signatures attest to data, not substance"); }

  fs.writeFileSync(__dirname + "/scenarios/plan.json", JSON.stringify(out, null, 1));
  fs.writeFileSync(__dirname + "/scenarios/registry.json", stringify({ _note: "public keys the verifier trusts (demo)", dealer: keys.dealer.pub, counterparty: keys.cpty.pub, custodian: keys.cust.pub }));
  console.log(Object.keys(out).join(" "));
})();
