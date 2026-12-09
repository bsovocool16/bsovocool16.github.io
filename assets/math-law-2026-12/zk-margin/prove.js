// Proves each scenario, verifies it, then tries tampered public figures.
const snarkjs = require("snarkjs");
const fs = require("fs");
const p = 21888242871839275222246405745257275088548364400416034343698204186575808495617n;
const norm = (x) => { const v = BigInt(x); return (v < 0n ? v + p : v).toString(); };
const names = ["tradeCommit", "collCommit", "imDollars", "collDollars", "compliant", "threshold", "fxDouble"];
(async () => {
  const vk = JSON.parse(fs.readFileSync("setup/verification_key.json"));
  const results = {};
  for (const f of fs.readdirSync("scenarios").filter(f => f.endsWith(".input.json")).sort()) {
    const name = f.replace(".input.json", "");
    const raw = JSON.parse(fs.readFileSync("scenarios/" + f));
    const inp = {};
    for (const [k, v] of Object.entries(raw)) inp[k] = Array.isArray(v) ? v.map(norm) : norm(v);
    const t0 = Date.now();
    const { proof, publicSignals } = await snarkjs.groth16.fullProve(inp, "build/margin_js/margin.wasm", "setup/margin.zkey");
    const proveMs = Date.now() - t0;
    const t1 = Date.now();
    const ok = await snarkjs.groth16.verify(vk, publicSignals, proof);
    const verifyMs = Date.now() - t1;
    fs.writeFileSync(`scenarios/${name}.proof.json`, JSON.stringify(proof, null, 1));
    fs.writeFileSync(`scenarios/${name}.public.json`, JSON.stringify(publicSignals, null, 1));
    const pub = Object.fromEntries(names.map((n, i) => [n, publicSignals[i]]));
    // Tamper tests: lower the IM by $1, raise collateral by $1, flip compliance, swap trade commitment
    const tamper = {};
    const tries = { imMinus1: [2, -1n], collPlus1: [3, 1n], flipCompliant: [4, null], otherTrades: [0, 1n], otherCollateral: [1, 1n], lowerThreshold: [5, -1n], flipFxReading: [6, null] };
    for (const [label, [idx, d]] of Object.entries(tries)) {
      const ps = [...publicSignals];
      ps[idx] = d === null ? (1n - BigInt(ps[idx])).toString() : (BigInt(ps[idx]) + d).toString();
      tamper[label] = await snarkjs.groth16.verify(vk, ps, proof);
    }
    results[name] = { verified: ok, proveMs, verifyMs, proofBytes: JSON.stringify(proof).length, public: pub, tamperedAccepted: tamper };
    console.log(name, JSON.stringify(results[name]));
  }
  fs.writeFileSync("scenarios/results.json", JSON.stringify(results, null, 1));
  process.exit(0);
})();
