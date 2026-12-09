# Why do we win or lose quotes?

Tests the 16 sales beliefs in `hypotheses.csv` against the data in `csv/`. The result is `site/index.html`.

Part 2 note: `PART2.md`.

## Run

Needs [uv](https://docs.astral.sh/uv/).

```
uv run run.py
```

It runs four steps, each writing files you can inspect:

1. `clean.py`: csv/ → data/clean/
2. `build_tables.py`: → data/analysis/ (one row per quote, one per part line)
3. `hypotheses.py`: → data/evidence.json
4. `report.py`: → site/index.html

`eda/` holds the first look at the raw data (`eda/FINDINGS.md`). It was the starting point, so some of its findings may conflict with the final analysis.

## Choices

**Won = SAP order.** A line is won if it has a sales order. A quote's won share is ordered value ÷ quoted value. Salesforce agrees on 97% of its wins and 99% of its losses, but its stage is typed by hand, so it only gives loss reasons.

**Cleaning**
- Dropped 60 exact duplicate lines.
- Missing `net_value_eur` recomputed as price × quantity. It matches on every line where it is present.
- `creation_date` cleared when `valid_to` isn't 30, 60 or 90 days later. This catches the bulk date 2025-09-12.
- Customer name → SAP id: exact match, then normalised name, then the ship's manager.
- Salesforce quote refs cut down to the 8-digit SAP number (`Q-21100504`, `21100504 rev 2`).
- One opportunity per quote: drop the one marked duplicate, else keep the closed, newest one.
- Quotes from the last 66 days dropped: 99% of orders arrive within that time.

**Data Quality**
- List price exists on only 25% of lines, I used median instead
- "Model estimate" = linear regression of won share on price, value, lines, response time, earlier orders, account class, package and team, with robust errors. It's an estimate, not ground truth. R² is 0.05
- There is no way to track the salespeople individually
- Stock is one single snapshot and we can't use it for analysis
- Request dates are logged on only 43% of quotes. Logged and unlogged quotes win the same (34%), and the logging rate is flat across offices, packages, account classes, value, lines, price and years, so H3 isn't biased by it
- Customer names are not unified
- Creation date of '2025-09-12' seems like a data dump artifact that causes anomalies

## AI tools

Claude Code wrote the code and the data cleaning. It also created a first draft on the findings - on which I iterated and edited manually with corrections on graphs and analysis. There is no need for LLM to test the hypothesis - every check is done deterministally, with code produced by an LLM. 

I created this README.
