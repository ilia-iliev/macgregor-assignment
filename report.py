"""Build site/index.html from data/evidence.json and findings.py. Refuses to build if the text quotes a number the evidence doesn't hold."""

import json
import re
from html import escape
from pathlib import Path

import pandas as pd

from findings import FINDINGS, SUMMARY, VERDICTS

ROOT = Path(__file__).resolve().parent
EVIDENCE_FILE = ROOT / "data" / "evidence.json"
TABLE_DIR = ROOT / "data" / "analysis"
CLEAN_QUOTES = ROOT / "data" / "clean" / "sap_quote_lines.csv"
PAGE = ROOT / "site" / "index.html"
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")  # skips ids like H11


def numbers_in(text):
    return [float(n) for n in NUMBER.findall(str(text).replace(",", ""))]


def evidence_numbers(item):
    """Every number in a hypothesis's evidence, as stored and as a percentage."""
    found = numbers_in(item["note"])
    for records in [item["table"], *item["checks"].values()]:
        for record in records:
            for key, value in record.items():
                found += numbers_in(key)
                if isinstance(value, int | float) and not isinstance(value, bool):
                    found += [value, value * 100]
                else:
                    found += numbers_in(value)
    return found


def unsupported_numbers(finding, item):
    known = evidence_numbers(item)
    sentences = [*finding["text"], finding.get("check", "")]
    quoted = [n for sentence in sentences for n in numbers_in(sentence)]
    return [n for n in quoted if not any(abs(n - k) < 1 for k in known)]


def check_text(evidence):
    problems = {f["id"]: unsupported_numbers(f, evidence[f["id"]]) for f in FINDINGS}
    problems = {hid: numbers for hid, numbers in problems.items() if numbers}
    if problems:
        raise ValueError(f"text quotes numbers not in the evidence: {problems}")


def chart_groups(chart, item):
    """Group label -> column values, in evidence order."""
    records = (
        item["table"] if chart["source"] == "table" else item["checks"][chart["source"]]
    )
    groups = {}
    for record in records:
        label = str(next(iter(record.values())))
        if label in chart.get("drop", []):
            continue
        if chart.get("pivot"):
            label = label.split("-")[0]
        label = chart.get("labels", {}).get(label, label).replace("-", "–")
        groups.setdefault(label, []).extend(record[key] for key in chart["values"])
    return groups


def fmt(value, unit):
    if unit == "count":
        return f"{value:.0f}"
    if unit == "eur100":
        return f"€{value * 100:.0f}"
    return f"{value:.0%}"


def render_legend(chart):
    names = chart.get("legend", [])
    items = [
        f'<span><i class="{"ref" if i < len(names) - 1 else ""}"></i>{escape(name)}</span>'
        for i, name in enumerate(names)
    ]
    return f'<div class="legend">{"".join(items)}</div>' if items else ""


def render_group(label, values, chart, scale):
    units = chart.get("units", [chart.get("unit", "share")] * len(values))
    names = chart.get("legend", [""])
    dim = "dim" if label not in chart.get("highlight", [label]) else ""
    bars = "".join(
        f'<div class="bar{" ref" if i < len(values) - 1 else ""}" style="height:{v / scale:.1%}"'
        f' title="{escape(label)} {escape(names[i])}: {fmt(v, units[i])}"><span>{fmt(v, units[i])}</span></div>'
        for i, v in enumerate(values)
    )
    return f'<div class="grp {dim}"><div class="bars">{bars}</div><div class="xl">{escape(label)}</div></div>'


def render_chart(chart, item):
    groups = chart_groups(chart, item)
    scale = max(v for values in groups.values() for v in values) / 0.85
    dense = " dense" if sum(map(len, groups.values())) > 12 else ""
    columns = "".join(
        render_group(label, values, chart, scale) for label, values in groups.items()
    )
    return (
        f'<figure><div class="yt">{escape(chart["y"])}</div>{render_legend(chart)}'
        f'<div class="plot{dense}" style="--n:{len(groups)}">{columns}</div>'
        f"<figcaption>{escape(chart['x'])}</figcaption></figure>"
    )


def render_section(finding, item):
    verdict = finding["verdict"]
    text = "".join(f"<p>{escape(s)}</p>" for s in finding["text"])
    check = (
        f'<p class="check">{escape(finding["check"])}</p>' if "check" in finding else ""
    )
    chart = render_chart(finding["chart"], item) if "chart" in finding else ""
    return f"""
<section class="h" id="{finding["id"].lower()}">
 <div class="words">
  <p class="tag v-{VERDICTS.index(verdict)}">{escape(verdict)}</p>
  <h3><span>{finding["id"]}</span> {escape(item["title"])}</h3>
  {text}{check}
 </div>
 {chart}
</section>"""


def render_board():
    cells = [
        f'<a class="cell" href="#{f["id"].lower()}"><span>{f["id"]}</span>{escape(f["short"])}'
        f'<em class="tag v-{VERDICTS.index(f["verdict"])}">{escape(f["verdict"])}</em></a>'
        for f in FINDINGS
    ]
    return f'<div class="board">{"".join(cells)}</div>'


def facts():
    quotes = pd.read_csv(TABLE_DIR / "quotes.csv", parse_dates=["creation_date"])
    lines = pd.read_csv(TABLE_DIR / "lines.csv")
    all_quotes = pd.read_csv(
        CLEAN_QUOTES, usecols=["quotation_number"]
    ).quotation_number.nunique()
    return {
        "quotes": len(quotes),
        "lines": len(lines),
        "won": quotes.won_share.mean(),
        "first": quotes.creation_date.min(),
        "last": quotes.creation_date.max(),
        "recent": all_quotes - len(quotes),
        "undated": quotes.creation_date.isna().sum(),
        "true": sum(finding["verdict"] == VERDICTS[0] for finding in FINDINGS),
    }


def page(sections, board, f):
    period = f"{f['first']:%b %Y} to {f['last']:%b %Y}"
    style = (ROOT / "site_style.css").read_text()
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Why do we win or lose quotes?</title>
<meta name="claude:search" content="A report for sales managers that tests sixteen common beliefs about why sales quotes are won or lost. Each belief gets a verdict, a few plain sentences and a bar chart. It reads like a newspaper analysis page with a scoreboard of verdicts at the top.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>{style}</style></head><body>
<header class="band top">
 <p class="red">Quote analysis · {period}</p>
 <h1>Why do we win or lose quotes?</h1>
 <p class="lead">{escape(SUMMARY)}</p>
 <div class="figs">
  <div><b>{f["quotes"]:,}</b><span>quotes tested</span></div>
  <div><b>{f["won"]:.0%}</b><span>mean won share</span></div>
  <div><b>{f["true"]} of {len(FINDINGS)}</b><span>beliefs true</span></div>
 </div>
 {board}
</header>
<main class="band">{"".join(sections)}</main>
<footer class="band method">
 <h2>How to read this</h2>
 <div class="cols">
  <div><h3>Measures</h3><p>Won share: ordered value ÷ quoted value, so a half-ordered quote counts as half won.</p></div>
  <div><h3>Model estimate</h3><p>Linear regression on the cleaned data. Input fields: price vs median, value, line count, response time, earlier orders, account class, package, sales team. Output field is won share.</p></div>
  <div><h3>Left out</h3><p>{f["recent"]:,} recent quotes: their orders may not have arrived yet. {f["undated"]:,} quotes with an overwritten creation date are kept, but left out of response time and earlier orders.</p></div>
  <div><h3>AI</h3><p>Claude Code wrote the analysis code. Graphs, conclusions and verdicts reviewed by me.</p></div>
 </div>
 <p class="small">Data: SAP quotes and orders, Salesforce opportunities, PLM parts and stock, {period}. {f["quotes"]:,} quotes, {f["lines"]:,} part lines. Dummy data made up for this assignment.</p>
</footer>
</body></html>"""


def main():
    evidence = {item["id"]: item for item in json.loads(EVIDENCE_FILE.read_text())}
    check_text(evidence)
    f = facts()
    sections = [
        render_section(finding, evidence[finding["id"]]) for finding in FINDINGS
    ]
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(page(sections, render_board(), f))
    print(
        f"checked the numbers in {len(FINDINGS)} findings, wrote {PAGE.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
