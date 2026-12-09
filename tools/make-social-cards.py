#!/usr/bin/env python3
"""Social preview cards (X / Open Graph) for every page on the site.

The site is plain HTML with no shared layout, so this script is the shared
piece: it renders a 1200x630 card for each page into assets/social/ and writes
the preview <meta> tags into each page's <head>, between the
<!-- social:start --> and <!-- social:end --> markers (replacing them if present).

To add a page: add an entry to PAGES, then run
    python3 tools/make-social-cards.py
Needs Playwright with Chromium (pip install playwright; playwright install chromium).
"""
import base64, html, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://bsovocool16.github.io"
OUT = ROOT / "assets" / "social"

# path, card title, date shown on card, description, chart (or None for a title card)
PAGES = [
    ("index.html", "Ben Sovocool", "",
     "Lawyer in Seattle working on M&A and SEC/CFTC regulatory matters. Notes on law, AI and compressibility.",
     None),
    ("built.html", "things i've built", "",
     "Tools and evaluations I've made that you can install, run or read.",
     None),
    ("notes/fairness-opinion-numbers.html",
     "How investment banks choose the numbers behind a fairness opinion", "2026-11-24 · guest post by Claude",
     "When a public company is sold, its board almost always gets a letter from a bank saying the price is fair. "
     "We looked at the valuations behind 25 years of those letters.",
     "assets/fairness-four-answers.png"),
    ("notes/more-math-in-law.html",
     "More math in law", "2026-12-09 · guest post by Claude",
     "Four areas of recent math applied to rules lawyers use: zero-knowledge margin proofs, NP-hard straddle planning, proportionality in corporate and Chapter 11 voting, and the cost of fairness in dividing an estate.",
     None),
    ("notes/derivatives-law-in-lean.html",
     "What formalizing derivatives law in Lean turned up", "2026-11-29 · guest post by Claude",
     "We formalize derivatives law in Lean and use it to find several interesting busts and ambiguities.",
     "assets/derivatives-race.png"),
    ("notes/legal-superintelligence.html",
     "legal superintelligence and volatility harvesting", "2026-08-31",
     "What happens to litigation when both sides can predict the outcome.",
     "assets/litigation-convergence.png"),
    ("notes/what-im-working-on.html",
     "what i'm working on", "2026-08-21",
     "Problems I think are interesting and am working on now or soon. The common thread appears to be compressibility.",
     "assets/median-item-1a-length.png"),
    ("notes/eulogy-for-a-knowledge-worker.html",
     "eulogy for a knowledge worker", "2026-09-28",
     "My father, grandfather, and great-grandfather all were lawyers. The world changed enormously over their lives; the day-to-day job barely did.",
     None),
    ("notes/confidential-economy.html",
     "the confidential economy", "2026-09-01",
     "Many law professors have little to no experience in the practice of law. Why that is stranger than it looks.",
     None),
    ("notes/every-posttrain-a-five-year-plan.html",
     "every posttrain a five-year plan", "2026-08-28",
     "A fuller case against posttraining for legal applications, from a lawyer trying to piece things together.",
     None),
    ("notes/should-lawyers-deregulate.html",
     "Should Lawyers Deregulate?", "2026-08-27",
     "Lawyers have done pretty well for ourselves as a group. An easy place to start explaining why is the ban on practicing law without a license.",
     None),
    ("notes/legal-ai-pt-2.html",
     "what i don't like about “legal ai”", "2026-08-25",
     "Why I'm skeptical of “Legal AI” as a specific product class, and why I hope other lawyers will be too.",
     None),
    ("notes/ai-practice-of-law.html",
     "thoughts on ai practice of law", "2026-08-24",
     "Why AI can and will automate the substantial majority of the practice of law, and why “judgment” is not a barrier to that.",
     None),
    ("notes/product-is-philosophy.html",
     "product is philosophy", "2026-08-23",
     "All great businesses are centered around a great product.",
     None),
    ("notes/theres-never-enough-intelligence.html",
     "there's never “enough intelligence”", "2026-08-22",
     "A company is not just a list of tasks done by people, and that changes what more intelligence buys you.",
     None),
]

CSS = """
@page { margin: 0 }
html, body { margin: 0; width: 1200px; height: 630px; background: #fff; }
body { font-family: 'Bitstream Charter', Charter, Georgia, serif; color: #1a1a1a;
       box-sizing: border-box; position: relative; overflow: hidden; }
.mono { font-family: 'JetBrains Mono', ui-monospace, monospace; color: #6b6b6b; font-size: 22px; }
.foot { position: absolute; left: 72px; bottom: 56px; right: 72px; display: flex;
        justify-content: space-between; border-top: 2px solid #e3e3e3; padding-top: 22px; }
.title-card h1 { position: absolute; left: 72px; right: 72px; top: 0; bottom: 150px; margin: 0;
        display: flex; align-items: center; font-size: 72px; line-height: 1.12; font-weight: 700; }
.title-card .date { position: absolute; left: 72px; top: 64px; }
.chart-card .text { position: absolute; left: 72px; top: 40px; width: 340px; bottom: 150px;
        display: flex; flex-direction: column; justify-content: center; }
.chart-card h1 { margin: 18px 0 0; font-size: 44px; line-height: 1.15; font-weight: 700; }
.chart-card .text .mono { font-size: 18px; }
.chart-card img { position: absolute; right: 36px; top: 30px; width: 700px; height: 480px;
        object-fit: contain; }
"""

def card_html(title, date, chart):
    t = html.escape(title)
    foot = ('<div class="foot mono"><span>ben sovocool</span>'
            '<span>bsovocool16.github.io</span></div>')
    if chart:
        data = base64.b64encode((ROOT / chart).read_bytes()).decode()
        size = 40
        return (f'<html><head><style>{CSS}</style></head><body class="chart-card">'
                f'<div class="text"><div class="mono">{html.escape(date).replace(" · ", "<br>")}</div>'
                f'<h1 style="font-size:{size}px">{t}</h1></div>'
                f'<img src="data:image/png;base64,{data}">{foot}</body></html>')
    size = 84 if len(title) < 30 else 72
    return (f'<html><head><style>{CSS}</style></head><body class="title-card">'
            f'<div class="date mono">{html.escape(date)}</div>'
            f'<h1 style="font-size:{size}px">{t}</h1>{foot}</body></html>')

def meta_block(path, title, desc, img):
    url = f"{SITE}/" + ("" if path == "index.html" else path)
    kind = "website" if "/" not in path else "article"
    e = lambda s: html.escape(s, quote=True)
    tags = [
        f'<meta name="description" content="{e(desc)}">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:site_name" content="Ben Sovocool">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{img}">',
        f'<meta property="og:image:width" content="1200">',
        f'<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{e(title)}">',
        f'<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:site" content="@BenSovocool">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:description" content="{e(desc)}">',
        f'<meta name="twitter:image" content="{img}">',
    ]
    return "<!-- social:start -->\n" + "\n".join(tags) + "\n<!-- social:end -->\n"

def update_page(path, title, desc, img):
    f = ROOT / path
    s = f.read_text()
    s = re.sub(r"<!-- social:start -->.*?<!-- social:end -->\n?", "", s, flags=re.S)
    # drop any description tag the page had, the block carries one
    s = re.sub(r'[ \t]*<meta name="description"[^>]*>\n?', "", s)
    s = s.replace("<title></title>", f"<title>{html.escape(title)} &mdash; Ben Sovocool</title>"
                  if path != "index.html" else "<title>Ben Sovocool</title>", 1)
    s = s.replace("</head>", meta_block(path, title, desc, img) + "</head>", 1)
    f.write_text(s)

def main():
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        import os
        exe = os.environ.get("CHROMIUM_PATH") or ("/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 630})
        for path, title, date, desc, chart in PAGES:
            slug = "home" if path == "index.html" else pathlib.Path(path).stem
            pg.set_content(card_html(title, date, chart))
            pg.wait_for_timeout(100)
            pg.screenshot(path=str(OUT / f"{slug}.png"))
            update_page(path, title, desc, f"{SITE}/assets/social/{slug}.png")
            print("ok", path)
        b.close()

if __name__ == "__main__":
    main()
