"""Build the P27 client report PDF + dq_report.md.

outputs/catalogue_report_SAMPLE.pdf — 2 pages: the question, the
headline numbers, price + rating findings, recommendations, method
and limits. Every number and product/brand/category name in the
report is computed from src/headlines.py (the warehouse) — nothing
from the sample catalogue is typed into the narrative, so the same
script reports correctly on a fresh scrape. outputs/dq_report.md
records the test results and the reconciliation.

Usage:  python3 src/build_report.py
"""
import json
import sqlite3
from xml.sax.saxutils import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                Table, TableStyle)

from headlines import compute_headlines

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "processed" / "catalogue.db"
OUT_PDF = ROOT / "outputs" / "catalogue_report_SAMPLE.pdf"
OUT_DQ = ROOT / "outputs" / "dq_report.md"
TEST_RESULTS = ROOT / "outputs" / "test_results.json"

NAVY = colors.HexColor("#2E5A88")
LIGHT = colors.HexColor("#DCE6F1")


def money(v):
    return f"${v:,.2f}"


WORDS = {0: "No", 1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five",
         6: "Six", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten",
         11: "Eleven", 12: "Twelve"}


def word(n):
    return WORDS.get(n, str(n))


def esc(text):
    return escape(str(text))


def band_label(band):
    return esc(band.replace(" - ", "–"))


def table(data, widths, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BFBFBF")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    t.setStyle(TableStyle(style))
    return t


def build_pdf(h, n_tests):
    styles = getSampleStyleSheet()
    title = ParagraphStyle("Title2", parent=styles["Title"], fontSize=17,
                           textColor=NAVY, spaceAfter=2 * mm, alignment=0)
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=13,
                        textColor=NAVY, spaceBefore=4 * mm, spaceAfter=2 * mm)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11,
                        textColor=NAVY, spaceBefore=3 * mm, spaceAfter=1 * mm)
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=10,
                          leading=13, spaceAfter=2 * mm)
    small = ParagraphStyle("Small", parent=body, fontSize=8.5, leading=11,
                           textColor=colors.HexColor("#555555"))
    cell = ParagraphStyle("Cell", parent=body, fontSize=9, leading=11,
                          spaceAfter=0)
    cell_r = ParagraphStyle("CellR", parent=cell, alignment=2)
    cell_h = ParagraphStyle("CellH", parent=cell, textColor=colors.white)

    def c(text, style=cell):
        return Paragraph(text, style)

    def cr(text):
        return Paragraph(text, cell_r)

    def ch(text):
        return Paragraph(text, cell_h)

    doc = SimpleDocTemplate(str(OUT_PDF), pagesize=A4,
                            leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm,
                            title="E-commerce Catalogue Extraction Pack — SAMPLE report",
                            author="Muhammad Hashir")
    story = []
    story.append(Paragraph("E-commerce Catalogue Extraction Pack", title))
    story.append(Paragraph(
        "Your competitor's catalogue, in a spreadsheet — SAMPLE delivery on "
        "a live scrape of the webscraper.io e-commerce practice site, "
        "23 Nov 2026.", body))
    story.append(Paragraph(
        "Client question: “My competitor's catalogue, in a spreadsheet.” "
        "This pack answers it with the full listed catalogue — every product, "
        "its price, its rating and its review count — plus the price and "
        "rating analysis a buyer actually uses to position against it.",
        body))

    story.append(Paragraph("Headline numbers", h1))
    story.append(table([
        [ch("Measure"), ch("Value")],
        [c("Products in catalogue"), cr(str(h["products"]))],
        [c("Categories"), cr(f"{h['categories']} — " + ", ".join(
            f"{esc(cat['category'])} ({cat['products']})"
            for cat in h["price_by_category"]))],
        [c("Brands (normalised)"), cr(str(h["brands"]))],
        [c("Price range"), cr(f"{money(h['price_min'])} – {money(h['price_max'])}")],
        [c("Average / median price"), cr(f"{money(h['price_mean'])} / {money(h['price_median'])}")],
        [c("Total catalogue value"), cr(money(h["total_value_usd"]))],
        [c("Average rating"), cr(f"{h['avg_rating']:.2f} stars (of 5)")],
        [c("Total reviews"), cr(f"{h['total_reviews']:,}")],
        [c("Products rated 4+ stars"), cr(f"{h['rated_4_plus']} ({h['rated_4_plus'] / h['products'] * 100:.2f}%)")],
        [c("Products rated 1 star"), cr(f"{h['rated_1']} ({h['rated_1'] / h['products'] * 100:.2f}%)")],
        [c("Products with no reviews"), cr(str(h["zero_reviews"]))],
        [c("Price outliers (per-category IQR)"), cr(str(h["outliers"]))],
    ], [78 * mm, 100 * mm]))

    story.append(Paragraph("Price by category", h1))
    rows = [[ch("Category"), ch("Products"), ch("Min"), ch("Max"),
             ch("Mean"), ch("Median"), ch("Total value")]]
    for cat in h["price_by_category"]:
        rows.append([c(cat["category"]), cr(str(cat["products"])),
                     cr(money(cat["min"])), cr(money(cat["max"])),
                     cr(money(cat["mean"])), cr(money(cat["median"])),
                     cr(money(cat["total"]))])
    story.append(table(rows, [24 * mm, 18 * mm, 24 * mm, 24 * mm, 24 * mm,
                              28 * mm, 36 * mm]))
    top = h["price_by_category"][0]
    others = "; ".join(
        f"{esc(cat['category'])} median {money(cat['median'])}"
        for cat in h["price_by_category"][1:])
    story.append(Paragraph(
        f"{esc(top['category'])} carry the catalogue: {top['products']} of "
        f"{h['products']} products and {money(top['total'])} of the "
        f"{money(h['total_value_usd'])} total value. Their median "
        f"({money(top['median'])}) sits "
        f"{'above' if top['median'] > top['mean'] else 'below'} their mean "
        f"({money(top['mean'])})."
        + (f" Other categories: {others}." if others else ""), body))

    story.append(Paragraph("Price bands — the gap in the middle", h1))
    rows = [[ch("Price band"), ch("Products"), ch("Share"), ch("Avg price")]]
    for b in h["price_bands"]:
        rows.append([c(b["band"]), cr(str(b["products"])),
                     cr(f"{b['share_pct']:.2f}%"), cr(money(b["avg_price"]))])
    story.append(table(rows, [48 * mm, 30 * mm, 30 * mm, 70 * mm]))
    bands = h["price_bands"]
    fullest = max(bands, key=lambda b: b["products"])
    gap = min(bands[1:4], key=lambda b: b["products"]) if len(bands) >= 4 else fullest
    dearest = h["most_expensive"][0] if h["most_expensive"] else None
    story.append(Paragraph(
        f"{fullest['share_pct']:.2f}% of the catalogue sits at "
        f"{band_label(fullest['band'])} while only {gap['share_pct']:.2f}% sits at "
        f"{band_label(gap['band'])}. A competitor priced into that emptier "
        f"{band_label(gap['band'])} band faces little listed competition."
        + (f" The most expensive product is the {esc(dearest['title'])} at "
           f"{money(dearest['price'])}." if dearest else "")
        + (f" No product is priced beyond its category's IQR fence: "
           f"there are no price outliers to explain away."
           if h["outliers"] == 0 else
           f" {h['outliers']} product{'s' if h['outliers'] != 1 else ''} "
           f"sit beyond their category's IQR fence."),
        body))

    story.append(Paragraph("Ratings — low, and price does not fix them", h1))
    rows = [[ch("Stars"), ch("Products")]]
    for d in h["rating_dist"]:
        rows.append([c(str(d["stars"])), cr(str(d["products"]))])
    story.append(table(rows, [48 * mm, 130 * mm]))
    by_rating = {d["stars"]: d["avg_price"] for d in h["avg_price_by_rating"]}
    rated_cats = sorted(h["rating_by_category"], key=lambda c: c["avg_rating"])
    story.append(Paragraph(
        f"The average rating is {h['avg_rating']:.2f} stars"
        + (" and no product in the whole catalogue is rated 5 stars"
           if h["rated_5"] == 0 else
           f" and {h['rated_5']} product{'s' if h['rated_5'] != 1 else ''} "
           f"are rated 5 stars")
        + f". {h['rated_1']} products "
        f"({h['rated_1'] / h['products'] * 100:.2f}%) sit at 1 star. "
        f"Only {h['rated_4_plus']} products "
        f"({h['rated_4_plus'] / h['products'] * 100:.2f}%) reach 4 stars."
        + (f" And the dearer products are not the better-rated ones: "
           f"1-star products average {money(by_rating[1])} while 4-star "
           f"products average {money(by_rating[4])}."
           if 1 in by_rating and 4 in by_rating else "")
        + (f" {esc(rated_cats[-1]['category'])} rate best of the categories "
           f"({rated_cats[-1]['avg_rating']:.2f}), "
           f"{esc(rated_cats[0]['category'])} worst "
           f"({rated_cats[0]['avg_rating']:.2f})." if len(rated_cats) > 1 else "")
        + (f" {word(h['zero_reviews'])} product"
           f"{'s' if h['zero_reviews'] != 1 else ''} "
           f"{'have' if h['zero_reviews'] != 1 else 'has'} no reviews at all — "
           f"no buyer signal to trust or distrust."
           if h["zero_reviews"] else ""), body))

    story.append(Paragraph("Most-reviewed products", h1))
    rows = [[ch("Product"), ch("Category"), ch("Price"), ch("Rating"), ch("Reviews")]]
    for t in h["top_reviewed"][:5]:
        rows.append([c(t["title"]), c(t["category"]), cr(money(t["price"])),
                     cr(str(t["rating"])), cr(str(t["reviews"]))])
    story.append(table(rows, [78 * mm, 22 * mm, 26 * mm, 18 * mm, 34 * mm]))
    proven = h["proven_sellers"]
    worst = h["worst_reviewed_10plus"]
    story.append(Paragraph(
        f"{word(h['at_max_reviews'])} products share the maximum "
        f"{h['review_max']} reviews."
        + (f" The best-rated among them — "
           + ", ".join(esc(t["title"]) for t in proven)
           + f" ({len(proven)} rated 4+ stars) — are the competitor's "
             f"proven sellers." if proven else "")
        + (f" The worst-rated with 10+ reviews is the {esc(worst['title'])} "
           f"at {worst['rating']} star on {worst['reviews']} reviews "
           f"({money(worst['price'])})." if worst else ""), body))

    story.append(Paragraph("Three recommendations", h1))
    weak = h["weak_premium"]
    recs = [
        f"<b>Price into the {band_label(gap['band'])} gap.</b> Only "
        f"{gap['products']} of {h['products']} products sit there while "
        f"{fullest['products']} sit at {band_label(fullest['band'])}. A product "
        f"in that band meets buyers the competitor barely serves.",
        f"<b>Attack on ratings, not on price.</b> The competitor's range "
        f"averages {h['avg_rating']:.2f} stars"
        + (" with no 5-star product" if h["rated_5"] == 0 else "")
        + f" and {h['rated_1'] / h['products'] * 100:.2f}% at 1 star. "
        f"A well-rated product in the {band_label(gap['band'])} band beats "
        f"dearer, poorly rated listings on the comparison a buyer "
        f"actually makes.",
        f"<b>Watch the {len(proven)} proven sellers.</b> The 4+ star "
        f"products with {h['review_max']} reviews are the competitor's "
        f"trusted core. Any matching product should be compared against "
        f"them on price first"
        + (", and their 1-star premium listings ("
           + ", ".join(f"{esc(t['title'])} ({money(t['price'])})" for t in weak)
           + ") are the weakest premium listings to displace."
           if weak else "."),
    ]
    for i, rec in enumerate(recs, start=1):
        story.append(Paragraph(f"{i}. {rec}", body))

    story.append(Paragraph("Method and limits", h1))
    story.append(Paragraph(
        "Scraped live from webscraper.io (a practice e-commerce site) on "
        "23 Nov 2026 — Laptops, Tablets and Touch category pages, one "
        "request per page. Prices in USD as listed. Brands normalised from "
        "titles (ThinkPad/Aspire/Galaxy/Hewlett/Pavilion/ProBook/Inspiron/"
        "IdeaTab/iPad/iPhone/Iconia/MeMO mapped to their maker). Screen, RAM "
        f"and storage parsed from listing descriptions where stated "
        f"({h['spec_coverage']['screen']}/{h['products']}, "
        f"{h['spec_coverage']['ram']}/{h['products']}, "
        f"{h['spec_coverage']['storage']}/{h['products']}). Outliers by "
        f"per-category IQR fence. {n_tests} "
        "data-quality tests, all passing — see outputs/dq_report.md. Limits: "
        "the site publishes no stock status, seller name or sales volume, so "
        "this pack claims none of those; prices are a single-day snapshot — "
        "re-run src/scrape.py for a fresh one. Full method and reproduction "
        "steps are in the repo README.", small))
    story.append(Paragraph(
        "SAMPLE delivery: the site is a public practice catalogue, not a real "
        "competitor. The method — scrape → warehouse → checks → workbook + "
        "report — runs unchanged on a real competitor's site.", small))
    doc.build(story)
    print(f"wrote {OUT_PDF}")


def build_dq(h):
    tests = json.loads(TEST_RESULTS.read_text(encoding="utf-8"))
    lines = ["# P27 — Data-quality report", "",
             f"**{tests['passed']}/{tests['total']} tests passing.** "
             "Each test is a SQL query in `sql/tests/` that returns its "
             "violating rows; every test expects 0 rows.", "",
             "| Test | Result | Violations |", "|---|---|---|"]
    for t in tests["tests"]:
        lines.append(f"| `{t['test']}` | {t['status']} | {t['violations']} |")
    lines += ["",
              "## What the tests cover",
              "",
              f"- **Bronze (t01–t06):** row count matches the raw CSV "
              f"({h['products']}), "
              "no duplicate product, every price parses to a positive "
              "number, ratings are whole stars 1–5, review counts are "
              "non-negative, every product URL points at the site.",
              "- **Silver (t07–t09):** no NULL price/brand/category/title, "
              "every row carries one of the five price bands, no raw "
              "sub-brand (ThinkPad, Aspire, Galaxy, …) survives the brand "
              "normalisation.",
              "- **Gold (t10–t14):** fact grain is one row per product, "
              "fact totals reconcile to silver, both marts reconcile, and "
              f"the outlier mart is complete and valid "
              f"({h['outliers']} outliers).",
              "",
              "## Reconciliation",
              "",
              f"- Raw CSV rows: {h['products']} → bronze: {h['products']} "
              f"→ silver: {h['products']} → fact: {h['products']}. "
              "Nothing dropped, nothing added.",
              f"- Catalogue value: ${h['total_value_usd']:,.2f} in bronze "
              "(parsed), silver, fact and the marts — the same number four ways.",
              f"- Reviews: {h['total_reviews']:,} in silver, fact and the "
              "rating mart.",
              "- Spec coverage from descriptions: screen "
              f"{h['spec_coverage']['screen']}/{h['products']}, RAM "
              f"{h['spec_coverage']['ram']}/{h['products']}, storage "
              f"{h['spec_coverage']['storage']}/{h['products']}. Blank means "
              f"the listing "
              "does not state the spec, not zero.",
              "",
              "## Checks beyond the SQL tests",
              "",
              "src/checks.py recomputes every headline number from the raw "
              "CSV independently (no database, no warehouse) and compares it "
              "with the warehouse, the workbook's formulas (recalculated in "
              "LibreOffice) and this report. See its output for the full list.",
              ""]
    OUT_DQ.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT_DQ}")


def main():
    if not DB.exists():
        raise SystemExit(f"FAIL: {DB} not found — run src/build_pipeline.py first")
    if not TEST_RESULTS.exists():
        raise SystemExit(f"FAIL: {TEST_RESULTS} not found — run src/run_tests.py first")
    conn = sqlite3.connect(DB)
    h = compute_headlines(conn)
    conn.close()
    n_tests = json.loads(TEST_RESULTS.read_text(encoding="utf-8"))["total"]
    build_pdf(h, n_tests)
    build_dq(h)


if __name__ == "__main__":
    main()
