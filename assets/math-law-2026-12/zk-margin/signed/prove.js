// For each scenario: try to build a witness and a proof; verify it; check the public
// keys against the registry; then try tampered public inputs on any good proof.
// Usage: node signed/prove.js [--witness-only]
const snarkjs = require("snarkjs");
const fs = require("fs");
const { execFileSync } = require("child_process");
const D = __dirname;
const witnessOnly = process.argv.includes("--witness-only");
// public signal order: 5 outputs, then public inputs in declaration order
const names = ["valuationStmt", "custodyStmt", "imDollars", "collDollars", "compliant",
  "asOfDay", "nettingSetId", "custAccountId", "dealerKey.x", "dealerKey.y", "cptyKey.x", "cptyKey.y", "custKey.x", "custKey.y", "threshold", "fxDouble"];

(async () => {
  const plan = JSON.parse(fs.readFileSync(D + "/scenarios/plan.json"));
  const registry = JSON.parse(fs.readFileSync(D + "/scenarios/registry.json"));
  const vk = witnessOnly ? null : JSON.parse(fs.readFileSync(D + "/build/verification_key.json"));
  const results = {};
  for (const [name, sc] of Object.entries(plan)) {
    const input = JSON.parse(fs.readFileSync(`${D}/scenarios/${name}.input.json`));
    const r = { expected: sc.expect, why: sc.why };
    // independent reference model (../reference.py) on the same economics
    r.reference = JSON.parse(execFileSync("python3", ["-c",
      "import sys,json; sys.path.insert(0,'" + D + "/..'); from reference import evaluate; a=json.load(sys.stdin); print(json.dumps(evaluate(a['trades'],a['coll'],a['threshold'],a['double'])))"],
      { input: JSON.stringify(sc.reference) }).toString());
    try {
      const wtns = { type: "mem" };
      await snarkjs.wtns.calculate(input, D + "/build/signed_margin_js/signed_margin.wasm", wtns);
      r.witness = "built";
      if (!witnessOnly) {
        const t0 = Date.now();
        const { proof, publicSignals } = await snarkjs.groth16.prove(D + "/build/signed_margin.zkey", wtns);
        r.proveMs = Date.now() - t0;
        const t1 = Date.now();
        r.verified = await snarkjs.groth16.verify(vk, publicSignals, proof);
        r.verifyMs = Date.now() - t1;
        r.public = Object.fromEntries(names.map((n, i) => [n, publicSignals[i]]));
        r.keysMatchRegistry = publicSignals[8] === registry.dealer[0] && publicSignals[9] === registry.dealer[1] &&
          publicSignals[10] === registry.counterparty[0] && publicSignals[11] === registry.counterparty[1] &&
          publicSignals[12] === registry.custodian[0] && publicSignals[13] === registry.custodian[1];
        r.accepted = r.verified && r.keysMatchRegistry;
        r.matchesReference = publicSignals[2] === String(r.reference.imDollars) && publicSignals[3] === String(r.reference.collDollars) && publicSignals[4] === String(r.reference.compliant);
        fs.writeFileSync(`${D}/scenarios/${name}.proof.json`, JSON.stringify(proof, null, 1));
        fs.writeFileSync(`${D}/scenarios/${name}.public.json`, JSON.stringify(publicSignals, null, 1));
        if (r.accepted) {
          // a verifier must reject any change to a public figure
          const tamper = {};
          const tries = { imMinus1: [2, -1n], collPlus1: [3, 1n], flipCompliant: [4, null], otherValuationStmt: [0, 1n], otherCustodyStmt: [1, 1n],
            otherAsOfDay: [5, 1n], otherNettingSet: [6, 1n], otherAccount: [7, 1n], otherCptyKey: [10, 1n], otherCustKey: [12, 1n], lowerThreshold: [14, -1n], flipFxReading: [15, null] };
          for (const [label, [idx, d]] of Object.entries(tries)) {
            const ps = [...publicSignals];
            ps[idx] = d === null ? (1n - BigInt(ps[idx])).toString() : (BigInt(ps[idx]) + d).toString();
            tamper[label] = await snarkjs.groth16.verify(vk, ps, proof);
          }
          r.tamperedPublicAccepted = tamper;
        }
      }
    } catch (e) {
      r.witness = "rejected";
      const m = String(e.message || e); const ln = (m.match(/SignedMarginCompliance_\d+ line: (\d+)/) || [])[1]; r.error = m.split("\n")[0].slice(0, 120); r.brokenSignature = { "128": "dealer confirmation", "129": "counterparty confirmation", "157": "dealer valuation statement", "158": "counterparty valuation statement", "199": "custodian statement" }[ln] || ("constraint at line " + ln);
      r.accepted = false;
    }
    results[name] = r;
    console.log(name, r.witness, r.accepted === undefined ? "" : "accepted=" + r.accepted, r.public ? `IM=${r.public.imDollars} coll=${r.public.collDollars} compliant=${r.public.compliant}` : "", r.error || "");
  }
  if (!witnessOnly) fs.writeFileSync(D + "/scenarios/results.json", JSON.stringify(results, null, 1));
  process.exit(0);
})();
