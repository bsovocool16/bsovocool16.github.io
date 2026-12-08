// Turns the CDM-style netting set in book/ into signed records and circuit inputs.
// Each signer (dealer, counterparty, custodian) recomputes the Poseidon hash of the
// record from the record itself and signs it with EdDSA on BabyJubJub. Demo keys
// are derived from fixed seeds; in practice each party holds its own key.
const { buildPoseidon, buildEddsa } = require("circomlibjs");
const crypto = require("crypto");

const P = 21888242871839275222246405745257275088548364400416034343698204186575808495617n;
const TWO40 = 1n << 40n;
const TAG = { CONFIRM: 1n, VALUATION: 2n, CUSTODY: 3n };
const N = 16, M = 8;
const CLASS = { Credit: 0, Commodity: 1, Equity: 2, ForeignExchange: 3, CrossCurrency: 4, InterestRate: 5, Other: 6 };
const CTYPE = { Cash: 0, GovernmentDebt: 1, PooledFund: 2, CorporateDebt: 3, EquitySP500: 4, EquitySP1500: 5, Gold: 6 };

const day = (s) => BigInt(Date.parse(s + "T00:00:00Z") / 864e5);
// identifiers (UTI, netting set id, account id) map to field elements by SHA-256, top 248 bits
const idField = (s) => BigInt("0x" + crypto.createHash("sha256").update(s).digest("hex")) >> 8n;
const fe = (x) => ((BigInt(x) % P) + P) % P;

async function tools() {
  const poseidon = await buildPoseidon();
  const eddsa = await buildEddsa();
  const F = poseidon.F;
  const H = (xs) => F.toObject(poseidon(xs.map(fe)));
  const key = (seed) => {
    const prv = crypto.createHash("sha256").update("zk-margin demo key: " + seed).digest();
    const pub = eddsa.prv2pub(prv);
    return { prv, pub: [F.toObject(pub[0]), F.toObject(pub[1])] };
  };
  const sign = (k, msg) => {
    const s = eddsa.signPoseidon(k.prv, F.e(msg));
    return [s.S, F.toObject(s.R8[0]), F.toObject(s.R8[1])];
  };
  return { H, key, sign };
}

// Circuit fields for one CDM-style trade record
function tradeFields(t, nonce) {
  return {
    tradeId: idField(t.tradeIdentifier.issuer + "/" + t.tradeIdentifier.uti),
    cls: BigInt(CLASS[t.product.assetClass]),
    matDay: day(t.economicTerms.terminationDate),
    notional: BigInt(t.economicTerms.notional.amount),
    nonce,
  };
}
const confirmHash = (T, nsid, f) => T.H([TAG.CONFIRM, nsid, f.tradeId, f.cls, f.matDay, f.notional, f.nonce]);
const custLeaf = (T, c, salt) => T.H([CTYPE[c.type], c.residualMaturityDays, c.currencyMismatch ? 1 : 0, c.marketValue, salt]);

// Builds the signed package. `signers` lets a scenario substitute who signs what.
// Returns { records (what each party signed), input (circuit witness input), meta }.
function build(T, book, opts) {
  const o = Object.assign({ threshold: 50000000n, fxDouble: 0n }, opts);
  const nsid = idField(book.nettingSet.id);
  const acct = idField(book.custody.accountId);
  const asOf = day(book.asOfDate);
  const slots = [];
  for (let i = 0; i < N; i++) {
    const t = book.trades[i];
    if (!t) { slots.push({ active: 0n, f: { tradeId: 0n, cls: 0n, matDay: 0n, notional: 0n, nonce: 0n }, rc: 0n }); continue; }
    const nonce = t._nonce || (t._nonce = BigInt("0x" + crypto.randomBytes(25).toString("hex")));
    slots.push({ active: 1n, f: tradeFields(t, nonce), rc: BigInt(t.valuation.replacementCost) });
  }
  const confs = slots.map((s) => confirmHash(T, nsid, s.f));
  const vroot = T.H(slots.map((s, i) => T.H([confs[i], s.rc + TWO40, s.active])));
  const valStmt = T.H([TAG.VALUATION, nsid, asOf, vroot]);
  const pos = book.custody.positions.concat(Array(M - book.custody.positions.length).fill({ type: "Cash", residualMaturityDays: 0, currencyMismatch: false, marketValue: 0 }));
  const salt = book.custody._salt || (book.custody._salt = BigInt("0x" + crypto.randomBytes(25).toString("hex")));
  const croot = T.H(pos.map((c) => custLeaf(T, c, salt)));
  const custStmt = T.H([TAG.CUSTODY, acct, asOf, croot]);
  const zero = [0n, 0n, 0n];
  const k = o.keys;
  const confSigner = o.cptyConfSigner || k.cpty;
  return {
    hashes: { confs, valStmt, custStmt },
    input: {
      asOfDay: asOf, nettingSetId: nsid, custAccountId: acct,
      dealerKey: k.dealer.pub, cptyKey: k.cpty.pub, custKey: k.cust.pub,
      threshold: o.threshold, fxDouble: o.fxDouble,
      active: slots.map((s) => s.active), tradeId: slots.map((s) => s.f.tradeId), cls: slots.map((s) => s.f.cls),
      matDay: slots.map((s) => s.f.matDay), notional: slots.map((s) => s.f.notional), nonce: slots.map((s) => s.f.nonce),
      rc: slots.map((s) => fe(s.rc)),
      dealerConfSig: slots.map((s, i) => s.active ? T.sign(k.dealer, confs[i]) : zero),
      cptyConfSig: slots.map((s, i) => s.active ? T.sign(confSigner, confs[i]) : zero),
      dealerValSig: T.sign(k.dealer, valStmt), cptyValSig: T.sign(k.cpty, valStmt),
      ctype: pos.map((c) => BigInt(CTYPE[c.type])), cmat: pos.map((c) => BigInt(c.residualMaturityDays)),
      cmm: pos.map((c) => c.currencyMismatch ? 1n : 0n), cmv: pos.map((c) => BigInt(c.marketValue)),
      collSalt: salt, custSig: T.sign(k.cust, custStmt),
    },
    // for the independent reference model
    reference: {
      trades: slots.map((s) => ({ cls: Number(s.f.cls), dur: s.active ? Number(s.f.matDay - asOf) : 0, notional: Number(s.f.notional), rc: Number(s.rc) })),
      coll: pos.map((c) => ({ typ: CTYPE[c.type], mat: c.residualMaturityDays, mm: c.currencyMismatch ? 1 : 0, mv: c.marketValue })),
      threshold: Number(o.threshold), double: Number(o.fxDouble),
    },
  };
}

const stringify = (x) => JSON.stringify(x, (_, v) => typeof v === "bigint" ? v.toString() : v, 1);
module.exports = { tools, build, stringify, day, idField, N, M };
