pragma circom 2.1.6;
// TradeRate and Haircut, copied unchanged from ../margin.circom so the rule logic is identical.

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

