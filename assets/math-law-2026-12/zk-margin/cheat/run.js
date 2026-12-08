const fs=require("fs");
const p=21888242871839275222246405745257275088548364400416034343698204186575808495617n;
const norm=x=>{const v=BigInt(x);return v<0n?v+p:v;};
(async()=>{for (const name of ["cheat_im","cheat_cv"]) {
const wc=require(`./${name}_js/witness_calculator.js`);
const c=await wc(fs.readFileSync(`${__dirname}/${name}_js/${name}.wasm`));
const raw=JSON.parse(fs.readFileSync(`${__dirname}/../scenarios/2_undercollateralized.input.json`));const inp={};
for(const [k,v] of Object.entries(raw)) inp[k]=Array.isArray(v)?v.map(norm):norm(v);
try{await c.calculateWitness(inp,true);console.log(name,"CHEAT ACCEPTED");}catch(e){console.log(name,"CHEAT REJECTED:",String(e).split("\n")[0]);}}})();
