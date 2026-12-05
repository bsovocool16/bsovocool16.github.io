"""Figures for the BigLaw-through-the-crash guest post (notes/biglaw-through-the-crash.html).

Plain matplotlib defaults, matching the other charts on the site.
Run:  python tools/make-biglaw-figures.py
Reads tools/biglaw/*.csv (built in the study's own pipeline from ABA Required
Disclosures, NALP national figures and archived National Law Journal tables)
and writes PNGs into assets/. Prints the headline numbers the post quotes.
"""
import csv
import json
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.lines import Line2D

OUT = "assets/"
IN = "tools/biglaw/"


def rows(name):
    return list(csv.DictReader(open(IN + name)))


def f(v):
    return float(v) if v not in (None, "") else None


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT + name, dpi=150)
    plt.close(fig)


national = rows("national.csv")
sy = rows("school_year.csv")
ss = rows("school_summary.csv")
bo = rows("band_outcomes.csv")
small = {r["school"] for r in ss if r["small_n"] == "True"}
mid = lambda r: r["tier"] in ("Ranks 15-30", "Ranks 31-50")


def pooled(rs, lo, hi):
    j = g = 0.0
    for r in rs:
        if lo <= int(r["class_year"]) <= hi:
            j += f(r["jobs_501plus"]) or 0
            g += f(r["total_grads"]) or 0
    return 100 * j / g if g else None


# ---- headline numbers -------------------------------------------------------
nat = {int(r["class_year"]): r for r in national}
syk = [r for r in sy if r["school"] not in small]


def kept(filt):
    rs = [r for r in syk if filt(r)]
    return 100 * pooled(rs, 2011, 2012) / pooled(rs, 2017, 2019)


K = {
    "peak_jobs_2008": f(nat[2008]["jobs_501plus"]),
    "trough_jobs_2011": f(nat[2011]["jobs_501plus"]),
    "kept_all_ranked": kept(lambda r: r["rank"] != ""),
    "kept_t14": kept(lambda r: r["tier"] == "T14"),
    "kept_51_100": kept(lambda r: r["tier"] == "Ranks 51-100"),
    "kept_15_50_regional": kept(lambda r: mid(r) and r["reach"] == "Regional"),
    "kept_15_50_national": kept(lambda r: mid(r) and r["reach"] == "National"),
}

# ---- 1. national 501+ jobs --------------------------------------------------
yrs = sorted(nat)
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.axvspan(2009.5, 2013.5, color="gray", alpha=0.12)
ax.bar(yrs, [f(nat[y]["jobs_501plus"]) for y in yrs],
       color=["C1" if 2010 <= y <= 2013 else "C0" for y in yrs])
ax.text(2011.5, 7000, "crash", ha="center", fontsize=9, color="gray")
ax.set_ylabel("entry-level jobs at 501+ lawyer firms")
ax.set_xticks(range(2000, 2025, 4))
ax.set_title("BigLaw hiring fell 44% from 2008 to 2011")
save(fig, "biglaw-national.png")

# ---- 2. group lines with pre-crash estimates --------------------------------
groups = [
    ("T14", lambda r: r["tier"] == "T14", "C0"),
    ("15-50 national", lambda r: mid(r) and r["reach"] == "National", "C2"),
    ("15-50 regional", lambda r: mid(r) and r["reach"] == "Regional", "C1"),
    ("51-100 regional", lambda r: r["tier"] == "Ranks 51-100" and r["reach"] == "Regional", "C3"),
    ("all ABA schools", lambda r: True, "gray"),
]
g1011 = defaultdict(float)
for r in sy:
    if r["class_year"] in ("2010", "2011"):
        g1011[r["school"]] += (f(r["total_grads"]) or 0) / 2

fig, ax = plt.subplots(figsize=(7, 4.2))
ax.axvspan(2010.5, 2012.5, color="gray", alpha=0.12)
ax.axvspan(2016.5, 2019.5, color="gray", alpha=0.06)
group_est = {}
for name, filt, col in groups:
    if name == "all ABA schools":
        e05 = f(nat[2005]["pct_grads_501plus"])
        epk = (f(nat[2007]["pct_grads_501plus"]) + f(nat[2008]["pct_grads_501plus"])) / 2
    else:
        s = [r for r in ss if filt(r) and r["pct_501_peak_est"] and r["school"] in g1011]
        w = sum(g1011[r["school"]] for r in s)
        e05 = sum(g1011[r["school"]] * f(r["pct_501_2005_est"]) for r in s) / w
        epk = sum(g1011[r["school"]] * f(r["pct_501_peak_est"]) for r in s) / w
    rs = [r for r in sy if filt(r)]
    xs = list(range(2010, 2025))
    ys = [pooled(rs, y, y) for y in xs]
    group_est[name] = (e05, epk, ys[1:3])
    ls = "--" if name == "all ABA schools" else "-"
    ax.plot(xs, ys, color=col, lw=2 if ls == "-" else 1.5, ls=ls, label=name)
    ax.plot([2005, 2007.5, 2010], [e05, epk, ys[0]], color=col, lw=1, ls=":")
    ax.scatter([2005, 2007.5], [e05, epk], facecolor="white", edgecolor=col, zorder=3, s=22)
ax.text(2007.5, 1, "peak\n(est.)", ha="center", fontsize=8, color="gray")
ax.text(2011.5, 1, "trough", ha="center", fontsize=8, color="gray")
ax.text(2018, 1, "normal", ha="center", fontsize=8, color="gray")
ax.set_xticks([2005, 2007.5, 2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024])
ax.set_xticklabels(["2005", "07-08", "2010", "", "2014", "", "2018", "", "2022", ""])
ax.set_ylabel("% of all graduates at 501+ firms")
ax.set_ylim(0)
ax.legend(fontsize=8, loc="upper left", frameon=False)
ax.set_title("BigLaw share of graduates, by school group")
save(fig, "biglaw-groups.png")

# ---- 3. share kept at the trough, vs peak and vs normal ----------------------
tr = defaultdict(lambda: [0.0, 0.0])
for r in sy:
    if r["class_year"] in ("2011", "2012"):
        tr[r["school"]][0] += f(r["jobs_501plus"]) or 0
        tr[r["school"]][1] += f(r["total_grads"]) or 0
bars = []
for t in ["T14", "Ranks 15-30", "Ranks 31-50", "Ranks 51-100"]:
    for rc in ["National", "Mixed", "Regional"]:
        rs = [r for r in ss if r["tier"] == t and r["reach"] == rc and r["school"] not in small]
        peak = None
        rp = [r for r in rs if r["pct_501_peak_est"] and r["school"] in tr]
        if len(rp) >= 3:
            pk = sum(f(r["pct_501_peak_est"]) / 100 * tr[r["school"]][1] for r in rp)
            peak = 100 * sum(tr[r["school"]][0] for r in rp) / pk
        rsy = [r for r in syk if r["tier"] == t and r["reach"] == rc]
        n = len({r["school"] for r in rsy})
        norm = 100 * pooled(rsy, 2011, 2012) / pooled(rsy, 2017, 2019) if n >= 3 else None
        if peak is None and norm is None:
            continue
        lab = ("T14" if t == "T14" else t.replace("Ranks ", "")) + " " + rc.lower() + f" ({max(len(rp), n)})"
        bars.append((lab, peak, norm, "C0" if t == "T14" else {"National": "C2", "Mixed": "gray", "Regional": "C1"}[rc]))
K["bars"] = [(b[0], round(b[1] or 0), round(b[2] or 0)) for b in bars]

fig, ax = plt.subplots(figsize=(7, 4.4))
h = 0.38
for i, (lab, pk, no, col) in enumerate(bars):
    y = len(bars) - 1 - i
    if pk is not None:
        ax.barh(y + h / 2, pk, h, color=col)
        ax.text(pk + 1, y + h / 2, f"{pk:.0f}%", va="center", fontsize=8)
    if no is not None:
        ax.barh(y - h / 2, no, h, color=col, alpha=0.35)
        ax.text(no + 1, y - h / 2, f"{no:.0f}%", va="center", fontsize=8, color="dimgray")
ax.set_yticks(range(len(bars)))
ax.set_yticklabels([b[0] for b in bars][::-1], fontsize=9)
ax.set_xlim(0, 115)
ax.set_xlabel("2011-12 BigLaw share as % of the earlier/later share")
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="gray"),
                   plt.Rectangle((0, 0), 1, 1, color="gray", alpha=0.35)],
          labels=["vs 2007-08 peak (est.)", "vs 2017-19 normal"], fontsize=8, loc="lower right")
ax.set_title("How much BigLaw placement each group kept at the trough")
save(fig, "biglaw-kept.png")

# ---- 4. where everyone else went ---------------------------------------------
cats = [("firm_501", "BigLaw (501+)", "C0"), ("other_firms", "other law firms", "C1"),
        ("clerkship", "clerkships", "C2"), ("gov_pi", "government & public interest", "C4"),
        ("business_other", "business & other", "C5"), ("unemp_seek", "unemployed, seeking", "C3"),
        ("not_seeking_other", "not seeking / other", "lightgray")]
W = {"2005": (2005, 2005), "2011-12": (2011, 2012), "2017-19": (2017, 2019)}
bands = ["T14", "Ranks 15-30", "Ranks 31-50", "Ranks 51-100"]
labels, stacks = [], []
for b in bands:
    for w, (lo, hi) in W.items():
        rs = [r for r in bo if r["band"] == b and lo <= int(r["class_year"]) <= hi]
        g = sum(f(r["total_grads"]) or 0 for r in rs)
        labels.append(f"{b.replace('Ranks ', '')}  {w}")
        stacks.append([100 * sum(f(r[c]) or 0 for r in rs) / g for c, _, _ in cats])
K["mix"] = {l: [round(v, 1) for v in s] for l, s in zip(labels, stacks)}
fig, ax = plt.subplots(figsize=(7, 5))
ypos = []
for i in range(len(labels)):
    ypos.append(-(i + (i // 3) * 0.6))
for y, s in zip(ypos, stacks):
    x0 = 0
    for (c, lab, col), v in zip(cats, s):
        ax.barh(y, v, 0.8, left=x0, color=col, edgecolor="white", lw=0.5)
        if v > 6:
            ax.text(x0 + v / 2, y, f"{v:.0f}", ha="center", va="center", fontsize=7,
                    color="black" if col == "lightgray" else "white")
        x0 += v
ax.set_yticks(ypos)
ax.set_yticklabels(labels, fontsize=8)
ax.set_xlim(0, 100)
ax.set_xlabel("% of all graduates")
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c in cats],
          labels=[l for _, l, _ in cats], fontsize=7, ncol=4, loc="upper center",
          bbox_to_anchor=(0.5, -0.12), frameon=False)
ax.set_title("First outcome of every graduate, by rank band")
save(fig, "biglaw-outcomes.png")

# ---- 5. drawdown map ---------------------------------------------------------
M = json.load(open(IN + "map-albers.json"))
fig, ax = plt.subplots(figsize=(7, 4.6))
for poly in M["states"]:
    for ring in poly:
        ax.add_patch(Polygon(ring, closed=True, facecolor="#f4f4f4", edgecolor="#cccccc", lw=0.5))
mk = {"Regional": "o", "National": "D", "Mixed": "s"}


def dcol(d):
    if d is None:
        return "lightgray"
    return "C3" if d <= -60 else "C1" if d <= -30 else "darkgray" if d < 0 else "C2"


for r in sorted(ss, key=lambda r: -(f(r["jobs_yr_2017_19"]) or 0)):
    p = M["pts"].get(r["school"])
    if not p:
        continue
    d = f(r["drop_peak_to_trough"])
    if r["small_n"] == "True":
        ax.scatter(*p, marker=mk[r["reach"]], s=26, facecolor="none", edgecolor="gray", lw=0.8, zorder=3)
    else:
        ax.scatter(*p, marker=mk[r["reach"]], s=34, color=dcol(d), edgecolor="white", lw=0.5, zorder=4)
ax.set_xlim(0, 975)
ax.set_ylim(610, 0)
ax.set_aspect("equal")
ax.axis("off")
h1 = [Line2D([], [], ls="", marker="o", color=c, label=l) for c, l in
      [("C3", "fell >60%"), ("C1", "fell 30-60%"), ("darkgray", "fell <30%"), ("C2", "rose")]]
h2 = [Line2D([], [], ls="", marker=m, color="dimgray", label=l.lower()) for l, m in mk.items()]
h3 = [Line2D([], [], ls="", marker="o", markerfacecolor="none", color="gray", label="<5 jobs/yr")]
ax.legend(handles=h1 + h2 + h3, fontsize=7, ncol=4, loc="lower center",
          bbox_to_anchor=(0.5, -0.1), frameon=False)
ax.set_title("Change in BigLaw share, est. 2007-08 peak to 2011-12 trough")
save(fig, "biglaw-map.png")

K["group_est"] = {k: [round(v[0], 2), round(v[1], 2), [round(x, 2) for x in v[2]]] for k, v in group_est.items()}
print(json.dumps(K, indent=1))

# =============================================================================
# Part 2: admissions. Inputs: tools/biglaw/adm_*.csv and lsat_tranche_waterfall.csv,
# built from ABA 509 compilation files (fall 2011-2025) and archived ABA-LSAC
# Official Guide pages (fall 2004-2010; only fall 2006 covers every school).
# LSAT is expressed as a percentile of that year's national pool of entering
# students, so test changes (retake rules, LSAT-Flex, logic games) wash out.
# =============================================================================
ix = rows("adm_pre2011_index.csv")
gp = rows("adm_group_pct.csv")
tw = rows("lsat_tranche_waterfall.csv")
race = rows("adm_race.csv")
BANDCOL = {"T14": "C0", "15-50": "C2", "51-100": "C1", "Unranked": "gray"}

# ---- 6. two clocks: BigLaw jobs vs entering classes ---------------------------
fig, ax = plt.subplots(figsize=(7, 4.6))
ax.axvline(2008.7, color="gray", lw=0.8, ls=":")
ax.text(2008.8, 132, "Lehman", fontsize=8, color="gray")
ax.axvspan(2011.5, 2015.5, color="gray", alpha=0.10)
for band, col in BANDCOL.items():
    pts = sorted((int(r["year"]), f(r["matric_idx"]), int(r["n_schools"])) for r in ix if r["band"] == band)
    xs_ = [p[0] for p in pts]; ys_ = [p[1] for p in pts]
    pre = [p for p in pts if p[0] <= 2011]
    ax.plot([p[0] for p in pre], [p[1] for p in pre], color=col, lw=1, ls=":")
    post = [p for p in pts if p[0] >= 2011]
    ax.plot([p[0] for p in post], [p[1] for p in post], color=col, lw=2, label=f"entering class, {band.lower() if band == 'Unranked' else band}")
    ax.scatter([p[0] for p in pre if p[0] not in (2006, 2011)], [p[1] for p in pre if p[0] not in (2006, 2011)], facecolor="white", edgecolor=col, s=16, zorder=3)
j06 = f(nat[2006]["jobs_501plus"])
jy = [y for y in sorted(nat) if y >= 2004]
ax.plot(jy, [100 * f(nat[y]["jobs_501plus"]) / j06 for y in jy], color="black", lw=1.5, ls="--", label="BigLaw jobs (by graduating class)")
ax.axhline(100, color="lightgray", lw=0.8)
ax.set_xlim(2003.5, 2025.5)
ax.set_xticks(range(2004, 2026, 3))
ax.set_ylabel("index, 2006 = 100")
ax.legend(fontsize=7.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=3)
ax.set_title("BigLaw hiring broke with the class of 2010; enrollment held until 2012")
save(fig, "biglaw-adm-clocks.png")

# ---- 7. the tranche waterfall -------------------------------------------------
TORD = ["Top 2%", "2-5%", "5-10%", "10-25%", "25-50%", "Bottom 50%"]
GORD = [("Top 6", "C0"), ("7-14", "#6baed6"), ("15-30", "C2"), ("31-50", "#98df8a"), ("51-100", "C1"), ("Unranked", "lightgray")]
fig, axes = plt.subplots(1, 3, figsize=(9, 3.4), sharey=True)
for ax, yr in zip(axes, [2006, 2015, 2025]):
    for i, t in enumerate(TORD):
        x0 = 0
        for g_, col in GORD:
            v = sum(f(r["pct_of_tranche"]) for r in tw if r["year"] == str(yr) and r["tranche"] == t and r["group"] == g_)
            ax.barh(i, v, 0.8, left=x0, color=col, edgecolor="white", lw=0.5)
            if v >= 12:
                ax.text(x0 + v / 2, i, f"{v:.0f}", ha="center", va="center", fontsize=7,
                        color="black" if col in ("lightgray", "#98df8a", "#6baed6") else "white")
            x0 += v
    ax.set_title(f"fall {yr}", fontsize=10)
    ax.set_xlim(0, 100); ax.set_xticks([0, 50, 100])
axes[0].set_yticks(range(len(TORD))); axes[0].set_yticklabels(TORD); axes[0].invert_yaxis()
axes[0].set_ylabel("entering students, by LSAT rank")
axes[1].set_xlabel("% of the tranche enrolling at each group of schools (U.S. News 2011 rank)")
fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for _, c in GORD], labels=[g_ for g_, _ in GORD],
           fontsize=8, ncol=6, loc="lower center", frameon=False, bbox_to_anchor=(0.5, -0.02))
fig.suptitle("Where each LSAT tranche enrolled", fontsize=11)
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(OUT + "biglaw-adm-tranches.png", dpi=150); plt.close(fig)

# ---- 8. each group's median, as a percentile of the national entering class ----
fig, ax = plt.subplots(figsize=(7, 3.8))
for g_, col in GORD:
    pts = sorted((int(r["year"]), f(r["median_pct_wavg"])) for r in gp if r["group"] == g_)
    pts = [p for p in pts if p[0] >= 2011] ; p06 = [f(r["median_pct_wavg"]) for r in gp if r["group"] == g_ and r["year"] == "2006"][0]
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color="darkgray" if col == "lightgray" else col, lw=2, label=g_)
    ax.plot([2006, 2011], [p06, pts[0][1]], color="darkgray" if col == "lightgray" else col, lw=1, ls=":")
    ax.scatter([2006], [p06], facecolor="white", edgecolor="darkgray" if col == "lightgray" else col, s=18, zorder=3)
ax.axvspan(2011.5, 2015.5, color="gray", alpha=0.10)
ax.set_ylim(0, 100); ax.set_xticks([2006, 2011, 2013, 2015, 2017, 2019, 2021, 2023, 2025])
ax.set_ylabel("median student's percentile\namong all entering students")
ax.legend(fontsize=8, frameon=False, ncol=3, loc="lower right")
ax.set_title("The pecking order barely moved")
save(fig, "biglaw-adm-pecking.png")

# ---- 9. SFFA: change in 1L counts, 2022-23 vs 2024-25 -------------------------
def rsum(band, col, yrs):
    return sum(f(r[col]) for r in race if r["band"] == band and int(r["year"]) in yrs)
fig, ax = plt.subplots(figsize=(7, 3.4))
bands = ["T14", "15-50", "51-100", "Unranked"]
for k, (col, lab, c) in enumerate([("black", "Black", "C0"), ("hisp", "Hispanic", "C1"), ("total1L", "all 1Ls", "lightgray")]):
    vals = [100 * (rsum(b, col, (2024, 2025)) / rsum(b, col, (2022, 2023)) - 1) for b in bands]
    xs_ = [i + (k - 1) * 0.27 for i in range(len(bands))]
    ax.bar(xs_, vals, 0.27, color=c, label=lab)
    for x_, v in zip(xs_, vals):
        ax.text(x_, v + (0.6 if v >= 0 else -0.6), f"{v:+.0f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=7)
ax.axhline(0, color="black", lw=0.8)
ax.set_xticks(range(len(bands))); ax.set_xticklabels(["T14", "ranks 15-50", "ranks 51-100", "unranked"])
ax.set_ylabel("% change in first-years")
ax.legend(fontsize=8, frameon=False, ncol=3, loc="upper left")
ax.set_ylim(-20, 20)
ax.set_title("After SFFA: fewer Black students at the most selective schools")
save(fig, "biglaw-adm-sffa.png")

g = {(r["year"], r["group"]): r for r in gp}
print(json.dumps({
    "median_pct_51_100": [round(f(g[(y, "51-100")]["median_pct_wavg"]), 1) for y in ("2006", "2011", "2015", "2025")],
    "between_share_pct_scale": {y: round(f(g[(y, "Top 6")]["between_share_pct_scale"]), 3) for y in ("2006", "2011", "2015", "2019", "2024", "2025")},
}, indent=1))

# ---- 10. the squeeze: top-14 share of firm jobs, by firm size ---------------
def share(col_fn, tier_fn, yrs):
    out = []
    for y in yrs:
        rs = [r for r in sy if int(r["class_year"]) == y]
        tot = sum(col_fn(r) for r in rs)
        out.append(100 * sum(col_fn(r) for r in rs if tier_fn(r)) / tot)
    return out
yy = list(range(2010, 2025))
big = lambda r: f(r["jobs_501plus"]) or 0
midf = lambda r: (f(r["jobs_251_500"]) or 0) + (f(r["jobs_101_250"]) or 0)
t14 = lambda r: r["tier"] == "T14"
t51 = lambda r: r["tier"] == "Ranks 51-100"
fig, ax = plt.subplots(figsize=(7, 3.8))
ax.axvspan(2010.5, 2012.5, color="gray", alpha=0.12)
ax.plot(yy, share(big, t14, yy), color="C0", lw=2, label="top 14's share of 501+ firm jobs")
ax.plot(yy, share(midf, t14, yy), color="C0", lw=2, ls="--", label="top 14's share of 101-500 firm jobs")
ax.plot(yy, share(midf, t51, yy), color="C1", lw=2, ls="--", label="ranks 51-100's share of 101-500 firm jobs")
ax.text(2011.5, 3, "trough", ha="center", fontsize=8, color="gray")
ax.set_ylim(0, 62); ax.set_ylabel("% of all such jobs")
ax.legend(fontsize=8, frameon=False, loc="upper right")
ax.set_title("In the trough the top 14 took more of every tier; in the boom they left")
save(fig, "biglaw-squeeze.png")
SQ = {"t14_big": [round(v, 1) for v in share(big, t14, [2010, 2011, 2024])], "t14_mid": [round(v, 1) for v in share(midf, t14, [2010, 2011, 2012, 2024])],
      "r51_mid": [round(v, 1) for v in share(midf, t51, [2010, 2011, 2012, 2024])]}

# ---- 11. what a better-ranked school costs ---------------------------------
cg = rows("cost_by_group.csv")
CPI = 1.395  # CPI-U annual average 2024 / 2011
fig, ax = plt.subplots(figsize=(7, 3.4))
GO = ["Top 6", "7-14", "15-30", "31-50", "51-100", "Unranked"]
v11 = [f(next(r for r in cg if r["year"] == "2011" and r["group"] == g_)["net_coa_typ"]) * CPI / 1000 for g_ in GO]
v24 = [f(next(r for r in cg if r["year"] == "2024" and r["group"] == g_)["net_coa_typ"]) / 1000 for g_ in GO]
x = range(len(GO))
ax.bar([i - 0.2 for i in x], v11, 0.4, color="lightgray", label="2011 (in 2024 dollars)")
ax.bar([i + 0.2 for i in x], v24, 0.4, color="C0", label="2024")
for i, v in enumerate(v24):
    ax.text(i + 0.2, v + 1.5, f"${v:.0f}k", ha="center", fontsize=8)
ax.set_xticks(list(x)); ax.set_xticklabels(["top 6", "7-14", "15-30", "31-50", "51-100", "unranked"])
ax.set_ylabel("net cost of a year, $ thousands"); ax.set_ylim(0, 115)
ax.legend(fontsize=8, frameon=False, loc="upper right")
ax.set_title("The top got pricier; everyone else got cheaper")
save(fig, "biglaw-cost.png")
print(json.dumps({"squeeze": SQ, "cost_2011_real": [round(v) for v in v11], "cost_2024": [round(v) for v in v24]}))
