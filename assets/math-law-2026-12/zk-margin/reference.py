"""Plain reference model of the rule, written from the regulation text with exact
fractions, independent of the circuit's integer encoding. Used to cross-check the
circuit on generated portfolios."""
from fractions import Fraction as F
import json, random, sys

# 17 CFR 23.154(c)(1) gross initial margin rates, percent of notional
CLASSES = ["credit", "commodity", "equity", "fx", "xccy", "ir", "other"]
def im_rate(cls, dur_days):
    years_bucket = 0 if dur_days < 730 else (1 if dur_days < 1825 else 2)
    table = {
        "credit": [F(2), F(5), F(10)],
        "commodity": [F(15)] * 3,
        "equity": [F(15)] * 3,
        "fx": [F(6)] * 3,
        "xccy": [F(1), F(2), F(4)],
        "ir": [F(1), F(2), F(4)],
        "other": [F(15)] * 3,
    }
    return table[cls][years_bucket] / 100

# 17 CFR 23.156(a)(3) Table 1 haircuts, percent of market value
TYPES = ["cash", "govt", "fund", "corp", "eq500", "eq1500", "gold"]
def haircut(typ, mat_days, mismatch, double=0):
    b = 0 if mat_days < 365 else (1 if mat_days <= 1825 else 2)
    table = {
        "cash": [F(0)] * 3,
        "govt": [F("0.5"), F(2), F(4)],
        "fund": [F("0.5"), F(2), F(4)],
        "corp": [F(1), F(4), F(8)],
        "eq500": [F(15)] * 3,
        "eq1500": [F(25)] * 3,
        "gold": [F(15)] * 3,
    }
    h = table[typ][b] + (F(8) if mismatch else 0) + (F(8) if mismatch and double else 0)
    return h / 100

def evaluate(trades, coll, threshold, double=0):
    gross_im = sum(F(t["notional"]) * im_rate(CLASSES[t["cls"]], t["dur"]) for t in trades)
    gross_rc = sum(max(t["rc"], 0) for t in trades)
    net_rc = max(sum(t["rc"] for t in trades), 0)
    ngr = F(1) if gross_rc == 0 else F(net_rc, gross_rc)
    im = F(4, 10) * gross_im + F(6, 10) * ngr * gross_im          # 23.154(c)(2)(ii)
    cv = sum(F(c["mv"]) * (1 - haircut(TYPES[c["typ"]], c["mat"], c["mm"], double)) for c in coll)
    required = max(im - threshold, 0)                              # 23.154(a)(3)-(4)
    return {
        "imDollars": im.numerator // im.denominator,
        "collDollars": cv.numerator // cv.denominator,
        "compliant": int(cv >= required),
        "im": str(im), "cv": str(cv),
    }

N, M = 16, 8
def random_case(rng):
    nt = rng.randint(0, N)
    trades = []
    for i in range(N):
        if i < nt:
            dur = rng.choice([rng.randint(0, 20000), 729, 730, 731, 1824, 1825, 1826, 0])
            notional = rng.choice([rng.randint(0, 10**9), rng.randint(0, 2**40 - 1), 1])
            rc = rng.choice([rng.randint(-10**8, 10**8), rng.randint(-2**40, 2**40 - 1), 0, 1, -1])
            trades.append({"cls": rng.randint(0, 6), "dur": dur, "notional": notional, "rc": rc})
        else:
            trades.append({"cls": 0, "dur": 0, "notional": 0, "rc": 0})
    nc = rng.randint(0, M)
    coll = []
    for j in range(M):
        if j < nc:
            mat = rng.choice([rng.randint(0, 20000), 364, 365, 366, 1825, 1826])
            coll.append({"typ": rng.randint(0, 6), "mat": mat, "mm": rng.randint(0, 1),
                         "mv": rng.choice([rng.randint(0, 10**8), rng.randint(0, 2**40 - 1)])})
        else:
            coll.append({"typ": 0, "mat": 0, "mm": 0, "mv": 0})
    threshold = rng.choice([0, 50_000_000, rng.randint(0, 2**40 - 1)])
    return trades, coll, threshold

def to_circuit_input(trades, coll, threshold, tsalt, csalt, double=0):
    return {
        "cls": [t["cls"] for t in trades], "dur": [t["dur"] for t in trades],
        "notional": [t["notional"] for t in trades], "rc": [str(t["rc"]) for t in trades],
        "tradeSalt": str(tsalt),
        "ctype": [c["typ"] for c in coll], "cmat": [c["mat"] for c in coll],
        "cmm": [c["mm"] for c in coll], "cmv": [c["mv"] for c in coll],
        "collSalt": str(csalt), "threshold": str(threshold), "fxDouble": str(double),
    }

if __name__ == "__main__":
    n = int(sys.argv[1]); seed = int(sys.argv[2]); out = sys.argv[3]
    rng = random.Random(seed)
    cases = []
    for k in range(n):
        tr, co, th = random_case(rng)
        dbl = rng.randint(0, 1)
        # bias some cases toward the compliance boundary: post exactly enough cash
        if k % 5 == 0:
            ref = evaluate(tr, co, th, dbl)
            need = max(F(ref["im"]) - th, 0)
            cash = -(-need.numerator // need.denominator)  # ceil
            if cash < 2**40:
                co[0] = {"typ": 0, "mat": 0, "mm": 0, "mv": max(0, int(cash) - (k % 10 == 0))}
                for j in range(1, M): co[j] = {"typ": 0, "mat": 0, "mm": 0, "mv": 0}
        ref = evaluate(tr, co, th, dbl)
        cases.append({"input": to_circuit_input(tr, co, th, rng.getrandbits(200), rng.getrandbits(200), dbl),
                      "expect": ref})
    json.dump(cases, open(out, "w"))
