// Runs every generated case through the compiled circuit's witness generator and
// compares its public outputs with the reference model and with an independent
// Poseidon implementation of the commitments.
const fs = require("fs");
const wc = require("./build/margin_js/witness_calculator.js");
const { buildPoseidon } = require("circomlibjs");
(async () => {
  const poseidon = await buildPoseidon();
  const F = poseidon.F;
  const p = F.p;
  const calc = await wc(fs.readFileSync("build/margin_js/margin.wasm"));
  const cases = JSON.parse(fs.readFileSync(process.argv[2]));
  const norm = (x) => { let v = BigInt(x); return v < 0n ? v + p : v; };
  let bad = 0, rejected = 0;
  const T40 = 1n << 40n;
  for (let k = 0; k < cases.length; k++) {
    const c = cases[k];
    const inp = {};
    for (const [key, v] of Object.entries(c.input)) inp[key] = Array.isArray(v) ? v.map(norm) : norm(v);
    let w;
    try { w = await calc.calculateWitness(inp, true); }
    catch (e) { rejected++; console.log("REJECTED case", k, String(e).slice(0, 120)); continue; }
    const out = { tradeCommit: w[1], collCommit: w[2], imDollars: w[3], collDollars: w[4], compliant: w[5] };
    // independent commitment computation
    const leaves = c.input.cls.map((_, i) => poseidon([BigInt(c.input.cls[i]), BigInt(c.input.dur[i]),
      BigInt(c.input.notional[i]), BigInt(c.input.rc[i]) + T40, BigInt(c.input.tradeSalt)]));
    const tc = F.toObject(poseidon(leaves));
    const cleaves = c.input.ctype.map((_, j) => poseidon([BigInt(c.input.ctype[j]), BigInt(c.input.cmat[j]),
      BigInt(c.input.cmm[j]), BigInt(c.input.cmv[j]), BigInt(c.input.collSalt)]));
    const cc = F.toObject(poseidon(cleaves));
    const e = c.expect;
    const ok = out.imDollars === BigInt(e.imDollars) && out.collDollars === BigInt(e.collDollars) &&
      out.compliant === BigInt(e.compliant) && out.tradeCommit === tc && out.collCommit === cc;
    if (!ok) { bad++; if (bad < 5) console.log("MISMATCH", k, out, e, tc === out.tradeCommit, cc === out.collCommit); }
  }
  const comp = cases.filter(c => c.expect.compliant === 1).length;
  console.log(JSON.stringify({ cases: cases.length, mismatches: bad, rejected, compliantCases: comp }));
})();
