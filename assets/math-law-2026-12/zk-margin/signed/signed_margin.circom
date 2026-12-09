pragma circom 2.1.6;

// Signed-book version of ../margin.circom.
//
// The original circuit proves the arithmetic: "whatever book I committed to, the
// table-method IM and the haircut collateral value are these numbers." It does not
// stop the prover from committing to a book that isn't the real one. This version
// adds three kinds of signature, all checked inside the proof (EdDSA over the
// BabyJubJub curve, message = a Poseidon hash):
//
//   1. Confirmation. Each trade record (netting set, trade id, asset class, maturity
//      date, notional, nonce) is hashed, and BOTH counterparties sign that hash.
//      Changing any economic term of any trade breaks two signatures.
//   2. Valuation statement. For the as-of date, both counterparties sign one hash
//      covering every slot of the netting set: each trade's confirmation hash, its
//      replacement cost, and whether the slot is live. This is what stops a prover
//      from dropping an inconvenient trade, re-marking it, or reusing an old book;
//      per-trade signatures alone cannot catch an omission.
//   3. Custodial statement. The custodian signs a hash of the collateral account
//      (account id, as-of date, every item) so collateral can't be inflated.
//
// Residual maturity is no longer an input: it is computed as maturity date minus
// the public as-of date, so a stale book can't keep short-dated buckets.
//
// Public inputs: as-of date, netting set id, custodial account id, the three public
// keys (dealer, counterparty, custodian), threshold, fxDouble.
// Public outputs: the two signed statement hashes, IM, haircut collateral, compliant.

include "circomlib/circuits/comparators.circom";
include "circomlib/circuits/bitify.circom";
include "circomlib/circuits/poseidon.circom";
include "circomlib/circuits/eddsaposeidon.circom";
include "rules.circom";

// Domain-separation tags, so a signature on one kind of message can't be replayed
// as another kind.
function TAG_CONFIRM() { return 1; }
function TAG_VALUATION() { return 2; }
function TAG_CUSTODY() { return 3; }

template Sig() {
    signal input enabled;
    signal input A[2];
    signal input sig[3];   // S, R8x, R8y
    signal input msg;
    component v = EdDSAPoseidonVerifier();
    v.enabled <== enabled;
    v.Ax <== A[0]; v.Ay <== A[1];
    v.S <== sig[0]; v.R8x <== sig[1]; v.R8y <== sig[2];
    v.M <== msg;
}

template SignedMarginCompliance(N, M) {
    // ---- public inputs ----
    signal input asOfDay;          // days since 1970-01-01
    signal input nettingSetId;
    signal input custAccountId;
    signal input dealerKey[2];
    signal input cptyKey[2];
    signal input custKey[2];
    signal input threshold;
    signal input fxDouble;

    // ---- private: trades ----
    signal input active[N];        // 1 = live trade, 0 = empty slot
    signal input tradeId[N];
    signal input cls[N];
    signal input matDay[N];        // maturity date, days since 1970-01-01
    signal input notional[N];
    signal input nonce[N];         // random, makes each confirmation hash hiding
    signal input rc[N];            // replacement cost on as-of date (signed in statement)
    signal input dealerConfSig[N][3];
    signal input cptyConfSig[N][3];
    signal input dealerValSig[3];
    signal input cptyValSig[3];

    // ---- private: collateral ----
    signal input ctype[M];
    signal input cmat[M];
    signal input cmm[M];
    signal input cmv[M];
    signal input collSalt;
    signal input custSig[3];

    // ---- public outputs ----
    signal output valuationStmt;
    signal output custodyStmt;
    signal output imDollars;
    signal output collDollars;
    signal output compliant;

    var TWO40 = 1 << 40;
    component tBits = Num2Bits(40); tBits.in <== threshold;
    component aBits = Num2Bits(20); aBits.in <== asOfDay;
    fxDouble * (fxDouble - 1) === 0;

    // ---- trades: confirmations, residual maturity, IM ----
    component conf[N];
    component dSig[N]; component cSig[N];
    component rate[N];
    component durBits[N];
    component nBits[N];
    component rcBits[N];
    component vleaf[N];
    signal dur[N];
    signal g[N + 1]; signal gr[N + 1]; signal nt[N + 1];
    signal posPart[N]; signal gi[N];
    g[0] <== 0; gr[0] <== 0; nt[0] <== 0;
    for (var i = 0; i < N; i++) {
        active[i] * (active[i] - 1) === 0;
        // empty slots carry no terms
        (1 - active[i]) * tradeId[i] === 0;
        (1 - active[i]) * cls[i] === 0;
        (1 - active[i]) * matDay[i] === 0;
        (1 - active[i]) * notional[i] === 0;
        (1 - active[i]) * nonce[i] === 0;
        (1 - active[i]) * rc[i] === 0;

        conf[i] = Poseidon(7);
        conf[i].inputs[0] <== TAG_CONFIRM();
        conf[i].inputs[1] <== nettingSetId;
        conf[i].inputs[2] <== tradeId[i];
        conf[i].inputs[3] <== cls[i];
        conf[i].inputs[4] <== matDay[i];
        conf[i].inputs[5] <== notional[i];
        conf[i].inputs[6] <== nonce[i];

        dSig[i] = Sig(); dSig[i].enabled <== active[i]; dSig[i].A <== dealerKey; dSig[i].sig <== dealerConfSig[i]; dSig[i].msg <== conf[i].out;
        cSig[i] = Sig(); cSig[i].enabled <== active[i]; cSig[i].A <== cptyKey;   cSig[i].sig <== cptyConfSig[i];   cSig[i].msg <== conf[i].out;

        // residual maturity in days; must be 0..65535, so a matured trade can't be live
        dur[i] <== active[i] * (matDay[i] - asOfDay);
        durBits[i] = Num2Bits(16); durBits[i].in <== dur[i];

        rate[i] = TradeRate(); rate[i].cls <== cls[i]; rate[i].dur <== dur[i];
        nBits[i] = Num2Bits(40); nBits[i].in <== notional[i];
        rcBits[i] = Num2Bits(41); rcBits[i].in <== rc[i] + TWO40;
        posPart[i] <== rcBits[i].out[40] * rc[i];
        gi[i] <== notional[i] * rate[i].rate;
        g[i + 1] <== g[i] + gi[i];
        gr[i + 1] <== gr[i] + posPart[i];
        nt[i + 1] <== nt[i] + rc[i];

        vleaf[i] = Poseidon(3);
        vleaf[i].inputs[0] <== conf[i].out;
        vleaf[i].inputs[1] <== rc[i] + TWO40;
        vleaf[i].inputs[2] <== active[i];
    }
    component vroot = Poseidon(N);
    for (var i = 0; i < N; i++) { vroot.inputs[i] <== vleaf[i].out; }
    component vstmt = Poseidon(4);
    vstmt.inputs[0] <== TAG_VALUATION();
    vstmt.inputs[1] <== nettingSetId;
    vstmt.inputs[2] <== asOfDay;
    vstmt.inputs[3] <== vroot.out;
    valuationStmt <== vstmt.out;
    component dv = Sig(); dv.enabled <== 1; dv.A <== dealerKey; dv.sig <== dealerValSig; dv.msg <== vstmt.out;
    component cv_ = Sig(); cv_.enabled <== 1; cv_.A <== cptyKey; cv_.sig <== cptyValSig; cv_.msg <== vstmt.out;

    signal G; G <== g[N];
    signal gross; gross <== gr[N];
    component netBits = Num2Bits(46); netBits.in <== nt[N] + (1 << 45);
    signal netPos; netPos <== netBits.out[45] * nt[N];
    component gz = IsZero(); gz.in <== gross;
    signal grossE; grossE <== gross + gz.out;
    signal netE;   netE   <== netPos + gz.out;
    signal IMnum; IMnum <== G * (4 * grossE + 6 * netE);
    signal IMden; IMden <== 100000 * grossE;
    imDollars <-- IMnum \ IMden;
    signal imRem; imRem <== IMnum - imDollars * IMden;
    component imRemBits = Num2Bits(100); imRemBits.in <== imRem;
    component imGapBits = Num2Bits(100); imGapBits.in <== IMden - 1 - imRem;
    component imBits = Num2Bits(60); imBits.in <== imDollars;

    // ---- collateral: custodial statement + haircuts ----
    component hc[M]; component mvBits[M]; component cleaf[M];
    signal cv[M + 1]; signal cvi[M];
    cv[0] <== 0;
    for (var j = 0; j < M; j++) {
        hc[j] = Haircut(); hc[j].typ <== ctype[j]; hc[j].mat <== cmat[j]; hc[j].mm <== cmm[j]; hc[j].fxDouble <== fxDouble;
        mvBits[j] = Num2Bits(40); mvBits[j].in <== cmv[j];
        cvi[j] <== cmv[j] * (10000 - hc[j].hc);
        cv[j + 1] <== cv[j] + cvi[j];
        cleaf[j] = Poseidon(5);
        cleaf[j].inputs[0] <== ctype[j];
        cleaf[j].inputs[1] <== cmat[j];
        cleaf[j].inputs[2] <== cmm[j];
        cleaf[j].inputs[3] <== cmv[j];
        cleaf[j].inputs[4] <== collSalt;
    }
    component croot = Poseidon(M);
    for (var j = 0; j < M; j++) { croot.inputs[j] <== cleaf[j].out; }
    component cstmt = Poseidon(4);
    cstmt.inputs[0] <== TAG_CUSTODY();
    cstmt.inputs[1] <== custAccountId;
    cstmt.inputs[2] <== asOfDay;
    cstmt.inputs[3] <== croot.out;
    custodyStmt <== cstmt.out;
    component cs = Sig(); cs.enabled <== 1; cs.A <== custKey; cs.sig <== custSig; cs.msg <== cstmt.out;

    signal CVnum; CVnum <== cv[M];
    collDollars <-- CVnum \ 10000;
    signal cvRem; cvRem <== CVnum - collDollars * 10000;
    component cvRemBits = Num2Bits(14); cvRemBits.in <== cvRem;
    component cvGapBits = Num2Bits(14); cvGapBits.in <== 9999 - cvRem;

    signal lhs; lhs <== CVnum * IMden;
    signal tterm; tterm <== threshold * IMden;
    signal D; D <== lhs + tterm * 10000 - IMnum * 10000;
    component dBits = Num2Bits(126); dBits.in <== D + (1 << 125);
    compliant <== dBits.out[125];
}

component main {public [asOfDay, nettingSetId, custAccountId, dealerKey, cptyKey, custKey, threshold, fxDouble]} = SignedMarginCompliance(16, 8);
