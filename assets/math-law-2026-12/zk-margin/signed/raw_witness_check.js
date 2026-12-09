// The tamper scenarios fail at witness generation. This checks that the rejection
// comes from the constraint system, not just from asserts in the witness generator:
// take the honest witness, overwrite the 10y IRS notional wire (T1), and check the
// edited witness against the R1CS, then prove with it anyway and verify.
const snarkjs = require("snarkjs");
const fs = require("fs");
const D = __dirname;
(async () => {
  const input = JSON.parse(fs.readFileSync(D + "/scenarios/A1_honest_compliant.input.json"));
  const w = { type: "mem" };
  await snarkjs.wtns.calculate(input, D + "/build/signed_margin_js/signed_margin.wasm", w);
  fs.writeFileSync("/tmp/honest.wtns", w.data);
  const wit = await snarkjs.wtns.exportJson("/tmp/honest.wtns");
  // wire 0 is the constant 1; then 5 outputs, 11 public inputs, then private inputs in
  // declaration order: active[16], tradeId[16], cls[16], matDay[16], notional[16] ...
  const idx = 1 + 5 + 11 + 16 * 4;
  console.log("wire", idx, "holds", wit[idx].toString(), "(expect 900000000)");
  wit[idx] = 300000000n;
  // re-encode by patching the binary witness in place (section 2, 32-byte little-endian field elements)
  const buf = Buffer.from(w.data);
  // find the element by its current value instead of parsing offsets
  const le = (x) => { const b = Buffer.alloc(32); let v = x; for (let i = 0; i < 32; i++) { b[i] = Number(v & 255n); v >>= 8n; } return b; };
  const at = buf.indexOf(le(900000000n));
  le(300000000n).copy(buf, at);
  fs.writeFileSync("/tmp/tampered.wtns", buf);
  const ok = await snarkjs.wtns.check(D + "/build/signed_margin.r1cs", "/tmp/tampered.wtns", { info() {}, warn() {}, error() {} , debug() {} });
  console.log("edited witness satisfies R1CS:", ok);
  const { proof, publicSignals } = await snarkjs.groth16.prove(D + "/build/signed_margin.zkey", "/tmp/tampered.wtns");
  const vk = JSON.parse(fs.readFileSync(D + "/build/verification_key.json"));
  console.log("proof from edited witness verifies:", await snarkjs.groth16.verify(vk, publicSignals, proof));
  process.exit(0);
})();
