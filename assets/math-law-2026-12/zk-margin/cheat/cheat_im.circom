pragma circom 2.1.6;

// Zero-knowledge proof that a netting set's initial margin was computed under the
// CFTC standardized ("table") method, 17 CFR 23.154(c), and that the collateral
// collected, valued under the standardized haircut schedule, 17 CFR 23.156(a)(3),
// covers it after the initial margin threshold amount, 23.154(a)(3)-(4).
//
// Private: every trade and every collateral item, plus two salts.
// Public:  commitments to the trades and to the collateral, the threshold,
//          the initial margin (whole dollars, rounded down), the haircut value of
//          collateral (whole dollars, rounded down), and a compliance bit.
//
// Units: notionals, replacement costs, market values and the threshold are whole
// US dollars. Durations and residual maturities are whole days.

include "node_modules/circomlib/circuits/comparators.circom";
include "node_modules/circomlib/circuits/bitify.circom";
include "node_modules/circomlib/circuits/poseidon.circom";

// 1 if x == k, else 0 (k a constant)
template Is(k) {
    signal input x;
    signal output out;
    component e = IsEqual();
    e.in[0] <== x;
    e.in[1] <== k;
    out <== e.out;
}

// Gross initial margin rate for one trade, in basis points of notional.
// Asset class codes: 0 credit, 1 commodity, 2 equity, 3 FX, 4 cross-currency swap,
// 5 interest rate, 6 other.
// Duration buckets: under 730 days -> "0-2 years"; 730 to 1824 -> "2-5 years";
// 1825 and over -> "5+ years". The table does not say where exactly 2 or exactly
// 5 years fall; this circuit puts each boundary in the higher-rate bucket.
template TradeRate() {
    signal input cls;
    signal input dur;
    signal output rate;

    component dBits = Num2Bits(16); dBits.in <== dur;   // dur < 65536 days
    component lt2 = LessThan(16); lt2.in[0] <== dur; lt2.in[1] <== 730;
    component lt5 = LessThan(16); lt5.in[0] <== dur; lt5.in[1] <== 1825;
    signal b0; signal b1; signal b2;
    b0 <== lt2.out;
    b1 <== lt5.out - lt2.out;
    b2 <== 1 - lt5.out;

    component isC[7];
    for (var c = 0; c < 7; c++) { isC[c] = Is(c); isC[c].x <== cls; }
    // exactly one class must match, so cls is in 0..6
    isC[0].out + isC[1].out + isC[2].out + isC[3].out + isC[4].out + isC[5].out + isC[6].out === 1;

    signal credit;  credit  <== 200 * b0 + 500 * b1 + 1000 * b2;
    signal ratesTerm;  ratesTerm <== 100 * b0 + 200 * b1 + 400 * b2;   // IR and cross-currency

    signal p0; p0 <== isC[0].out * credit;
    signal p4; p4 <== isC[4].out * ratesTerm;
    signal p5; p5 <== isC[5].out * ratesTerm;
    rate <== p0 + 1500 * isC[1].out + 1500 * isC[2].out + 600 * isC[3].out + p4 + p5 + 1500 * isC[6].out;
}

// Haircut for one collateral item, in basis points of market value.
// Type codes: 0 cash in settlement currency's terms, 1 government debt,
// 2 redeemable pooled-fund securities, 3 corporate debt, 4 S&P 500 equity,
// 5 S&P 1500 (not S&P 500) equity, 6 gold.
// Maturity buckets: under 365 days -> "less than one year"; 365 to 1825 ->
// "between one and five years"; over 1825 -> "greater than five years".
// mm = 1 if the collateral currency differs from the settlement currency: one 8%
// add-on. (The 8% appears both in 23.156(a)(3)(i)(A) and as a row of Table 1; it
// is applied once when fxDouble = 0, the reading the prudential regulators' rule
// requires, and twice when fxDouble = 1, a literal reading of the CFTC text.
// fxDouble is public, so the verifier sees which reading the proof used.)
template Haircut() {
    signal input typ;
    signal input mat;
    signal input mm;
    signal input fxDouble;   // public choice of reading, see header
    signal output hc;

    component mBits = Num2Bits(16); mBits.in <== mat;
    mm * (mm - 1) === 0;
    component lt1 = LessThan(16); lt1.in[0] <== mat; lt1.in[1] <== 365;
    component le5 = LessThan(16); le5.in[0] <== mat; le5.in[1] <== 1826;
    signal m0; signal m1; signal m2;
    m0 <== lt1.out;
    m1 <== le5.out - lt1.out;
    m2 <== 1 - le5.out;

    component isT[7];
    for (var t = 0; t < 7; t++) { isT[t] = Is(t); isT[t].x <== typ; }
    isT[0].out + isT[1].out + isT[2].out + isT[3].out + isT[4].out + isT[5].out + isT[6].out === 1;

    signal govt; govt <== 50 * m0 + 200 * m1 + 400 * m2;
    signal corp; corp <== 100 * m0 + 400 * m1 + 800 * m2;
    signal q1; q1 <== isT[1].out * govt;
    signal q2; q2 <== isT[2].out * govt;
    signal q3; q3 <== isT[3].out * corp;
    signal dbl; dbl <== mm * fxDouble;
    hc <== q1 + q2 + q3 + 1500 * isT[4].out + 2500 * isT[5].out + 1500 * isT[6].out + 800 * mm + 800 * dbl;
}

template MarginCompliance(N, M) {
    // ---- private inputs ----
    signal input cls[N];
    signal input dur[N];
    signal input notional[N];
    signal input rc[N];          // replacement cost, may be negative (field element p - |x|)
    signal input tradeSalt;

    signal input ctype[M];
    signal input cmat[M];
    signal input cmm[M];
    signal input cmv[M];         // market value
    signal input collSalt;

    // ---- public inputs ----
    signal input threshold;
    signal input fxDouble;       // 0: currency add-on applied once; 1: applied twice

    // ---- public outputs ----
    signal output tradeCommit;
    signal output collCommit;
    signal output imDollars;     // floor of initial margin before threshold
    signal output collDollars;   // floor of haircut collateral value
    signal output compliant;     // 1 iff collateral value >= initial margin - threshold

    var TWO40 = 1 << 40;
    component tBits = Num2Bits(40); tBits.in <== threshold;
    fxDouble * (fxDouble - 1) === 0;

    // ---- trades ----
    component rate[N];
    component nBits[N];
    component rcBits[N];
    component leaf[N];
    signal g[N + 1];          // running gross IM numerator, in dollar-basis-points
    signal gr[N + 1];         // running gross replacement cost
    signal nt[N + 1];         // running net replacement cost (offset by N * 2^40)
    signal posPart[N];
    g[0] <== 0; gr[0] <== 0; nt[0] <== 0;
    signal gi[N];
    for (var i = 0; i < N; i++) {
        rate[i] = TradeRate(); rate[i].cls <== cls[i]; rate[i].dur <== dur[i];
        nBits[i] = Num2Bits(40); nBits[i].in <== notional[i];
        rcBits[i] = Num2Bits(41); rcBits[i].in <== rc[i] + TWO40;   // -2^40 <= rc < 2^40
        // rc >= 0 iff bit 40 of (rc + 2^40) is set
        posPart[i] <== rcBits[i].out[40] * rc[i];
        gi[i] <== notional[i] * rate[i].rate;
        g[i + 1] <== g[i] + gi[i];
        gr[i + 1] <== gr[i] + posPart[i];
        nt[i + 1] <== nt[i] + rc[i];

        leaf[i] = Poseidon(5);
        leaf[i].inputs[0] <== cls[i];
        leaf[i].inputs[1] <== dur[i];
        leaf[i].inputs[2] <== notional[i];
        leaf[i].inputs[3] <== rc[i] + TWO40;
        leaf[i].inputs[4] <== tradeSalt;
    }
    component troot = Poseidon(N);
    for (var i = 0; i < N; i++) { troot.inputs[i] <== leaf[i].out; }
    tradeCommit <== troot.out;

    signal G; G <== g[N];
    signal gross; gross <== gr[N];
    // net replacement cost, floored at zero
    component netBits = Num2Bits(46); netBits.in <== nt[N] + (1 << 45);
    signal netPos; netPos <== netBits.out[45] * nt[N];
    // if gross replacement cost is zero, the net-to-gross ratio is 1
    component gz = IsZero(); gz.in <== gross;
    signal grossE; grossE <== gross + gz.out;
    signal netE;   netE   <== netPos + gz.out;

    // IM = (G / 10^4) * (0.4 + 0.6 * netE / grossE) = IMnum / IMden
    signal IMnum; IMnum <== G * (4 * grossE + 6 * netE);
    signal IMden; IMden <== 100000 * grossE;

    // imDollars = floor(IMnum / IMden)
    imDollars <-- IMnum \ IMden - 1000000;
    signal imRem; imRem <== IMnum - imDollars * IMden;
    component imRemBits = Num2Bits(100); imRemBits.in <== imRem;
    component imGapBits = Num2Bits(100); imGapBits.in <== IMden - 1 - imRem;
    component imBits = Num2Bits(60); imBits.in <== imDollars;

    // ---- collateral ----
    component hc[M];
    component mvBits[M];
    component cleaf[M];
    signal cv[M + 1];
    signal cvi[M];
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
    collCommit <== croot.out;

    signal CVnum; CVnum <== cv[M];          // collateral value * 10^4
    collDollars <-- CVnum \ 10000;
    signal cvRem; cvRem <== CVnum - collDollars * 10000;
    component cvRemBits = Num2Bits(14); cvRemBits.in <== cvRem;
    component cvGapBits = Num2Bits(14); cvGapBits.in <== 9999 - cvRem;

    // compliant iff CVnum/10^4 >= IMnum/IMden - threshold
    //          iff CVnum*IMden + threshold*IMden*10^4 - IMnum*10^4 >= 0
    signal lhs; lhs <== CVnum * IMden;
    signal tterm; tterm <== threshold * IMden;
    signal D; D <== lhs + tterm * 10000 - IMnum * 10000;
    component dBits = Num2Bits(126); dBits.in <== D + (1 << 125);
    compliant <== dBits.out[125];
}

component main {public [threshold, fxDouble]} = MarginCompliance(16, 8);
