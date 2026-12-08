"""Builds demo scenarios as circuit inputs, plus the reference model's expected outputs."""
import json, secrets, sys
sys.path.insert(0, ".")
from reference import evaluate, to_circuit_input, N, M

def pad(trades, coll):
    trades = trades + [{"cls": 0, "dur": 0, "notional": 0, "rc": 0}] * (N - len(trades))
    coll = coll + [{"typ": 0, "mat": 0, "mm": 0, "mv": 0}] * (M - len(coll))
    return trades, coll

# A dealer's netting set with one hedge-fund counterparty (made-up figures).
# cls: 0 credit, 1 commodity, 2 equity, 3 fx, 4 xccy, 5 ir, 6 other
book = [
    {"cls": 5, "dur": 3650, "notional": 900_000_000, "rc": -8_200_000},   # 10y USD IRS
    {"cls": 5, "dur": 548,  "notional": 1_200_000_000, "rc": 3_100_000},   # 18m SOFR swap
    {"cls": 5, "dur": 1825, "notional": 400_000_000, "rc": 6_900_000},     # exactly 5y: boundary
    {"cls": 0, "dur": 1825, "notional": 250_000_000, "rc": -2_400_000},    # 5y CDX
    {"cls": 0, "dur": 1095, "notional": 120_000_000, "rc": 1_800_000},     # 3y single-name CDS
    {"cls": 3, "dur": 90,   "notional": 600_000_000, "rc": -5_500_000},    # 3m EURUSD forward
    {"cls": 4, "dur": 2555, "notional": 300_000_000, "rc": 9_700_000},     # 7y USD/JPY xccy
    {"cls": 2, "dur": 365,  "notional": 150_000_000, "rc": -3_300_000},    # 1y equity TRS
    {"cls": 1, "dur": 180,  "notional": 80_000_000,  "rc": 2_200_000},     # 6m oil swap
]
# Collateral the dealer holds (typ: 0 cash, 1 govt, 2 fund, 3 corp, 4 eq500, 5 eq1500, 6 gold)
good_coll = [
    {"typ": 0, "mat": 0,    "mm": 0, "mv": 20_000_000},   # USD cash
    {"typ": 1, "mat": 2190, "mm": 0, "mv": 25_000_000},   # 6y US Treasuries
    {"typ": 1, "mat": 400,  "mm": 1, "mv": 15_000_000},   # 13m Bunds (EUR, mismatch)
    {"typ": 4, "mat": 0,    "mm": 0, "mv": 20_000_000},   # S&P 500 stocks
]
thin_coll = [
    {"typ": 0, "mat": 0,    "mm": 0, "mv": 10_000_000},
    {"typ": 5, "mat": 0,    "mm": 0, "mv": 15_000_000},   # S&P 1500 non-500 stocks
]
threshold = 50_000_000

# Loophole: every existing trade is out of the money to the dealer (gross RC = 0, so
# net-to-gross ratio defaults to 1). Adding one $1 trade worth +$1 makes gross RC = 1
# and net RC floored at 0, so the ratio drops to 0 and IM falls by 60%.
ootm = [dict(t, rc=-abs(t["rc"])) for t in book]
ootm_plus1 = ootm + [{"cls": 5, "dur": 30, "notional": 1, "rc": 1}]
loophole_coll = [{"typ": 0, "mat": 0, "mm": 0, "mv": 25_000_000}]

scen = {
    "1_compliant": (book, good_coll),
    "1b_same_book_fx_haircut_twice": (book, good_coll, 1),
    "2_undercollateralized": (book, thin_coll),
    "3a_all_out_of_money": (ootm, loophole_coll),
    "3b_plus_one_dollar_trade": (ootm_plus1, loophole_coll),
}
summary = {}
for name, sc in scen.items():
    tr, co = pad(sc[0], sc[1]); dbl = sc[2] if len(sc) > 2 else 0
    inp = to_circuit_input(tr, co, threshold, secrets.randbits(200), secrets.randbits(200), dbl)
    json.dump(inp, open(f"scenarios/{name}.input.json", "w"), indent=1)
    summary[name] = evaluate(tr, co, threshold, dbl)
json.dump(summary, open("scenarios/expected.json", "w"), indent=1)
for k, v in summary.items(): print(k, v["imDollars"], v["collDollars"], v["compliant"])
