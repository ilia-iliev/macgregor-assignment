"""Test each hypothesis on the tables in data/analysis/. Prints the evidence and writes data/evidence.json.

The outcome is the won share: ordered value / quoted value for a quote (partly won counts in part),
ordered or not for a part line.
"""

import json

import numpy as np
import pandas as pd

from model import (
    MIN_CUSTOMER_QUOTES,
    MODEL_FACTORS,
    all_else_equal,
    bins,
    breakdown,
    customer_beyond_factors,
    fit_model,
    history_band,
    line_count,
    price_band,
    rates,
    response_band,
    team_beyond_office,
    value_band,
)
from paths import EVIDENCE_FILE, HYPOTHESES_FILE, ROOT, TABLE_DIR

TITLES = pd.read_csv(HYPOTHESES_FILE, index_col="id").hypothesis

pd.set_option("display.width", 200)


def load():
    quotes = pd.read_csv(TABLE_DIR / "quotes.csv", parse_dates=["creation_date"])
    lines = pd.read_csv(TABLE_DIR / "lines.csv")
    return quotes.assign(outcome=quotes.won_share), lines.assign(
        outcome=lines.won.astype(float)
    )


def result(hid, table, checks=None, note=""):
    return {
        "id": hid,
        "title": TITLES[hid],
        "table": table,
        "checks": checks or {},
        "note": note,
    }


def h1_price(quotes, lines, model):
    lines = lines.assign(price=price_band(lines.relative_price))
    return result(
        "H1",
        rates(lines, "price"),
        {
            "by part family": breakdown(lines, "price", "part_family"),
            "by office": breakdown(lines, "price", "plant"),
            "all else equal (quote level)": all_else_equal(model, "price"),
        },
        "Line net price vs the median net price of the same part over all quotes.",
    )


def h2_discount(quotes, lines, model):
    listed = lines[lines.list_price_eur.notna()]
    paid = listed.net_price_eur / listed.list_price_eur
    listed = listed.assign(
        discount=bins(
            1 - paid,
            [-np.inf, 0, 0.05, 0.1, 0.15, np.inf],
            ["Above list", "0-5%", "5-10%", "10-15%", "> 15%"],
        ),
        revenue=listed.outcome * paid,
    )
    table = rates(listed, "discount")
    revenue = listed.groupby("discount", observed=True).revenue.mean().round(3)
    list_vs_median = listed.relative_price / paid
    return result(
        "H2",
        table.assign(
            share=(table.n / table.n.sum()).round(3),
            **{"revenue per list euro": revenue},
        ),
        {
            "list price vs median price": pd.DataFrame(
                {
                    "median list / median price": [round(list_vs_median.median(), 3)],
                    "correlation of discount and price vs median": [
                        round((1 - paid).corr(listed.relative_price), 2)
                    ],
                }
            ),
            "by office": breakdown(listed, "discount", "plant"),
            "by product line": breakdown(listed, "discount", "product_line"),
            "with vs without list price": rates(
                lines.assign(has_list_price=lines.list_price_eur.notna()),
                "has_list_price",
            ),
        },
        f"List price on {len(listed) / len(lines):.0%} of part lines.",
    )


def h3_response(quotes, lines, model):
    timed = quotes[quotes.response_days.notna()]
    timed = timed.assign(response=response_band(timed.response_days))
    return result(
        "H3",
        rates(timed, "response").assign(share=lambda t: (t.n / t.n.sum()).round(3)),
        {
            "by office": breakdown(timed, "response", "plant"),
            "all else equal": all_else_equal(model, "response"),
        },
        f"Request date logged on {len(timed) / len(quotes):.0%} of quotes.",
    )


def customer_bands(won_share):
    edges, labels = (
        [-1, 0.2, 0.3, 0.4, 0.5, 2],
        ["<20%", "20-30%", "30-40%", "40-50%", "50%+"],
    )
    return bins(won_share, edges, labels).value_counts(sort=False).rename("customers")


def h4_customers(quotes, lines, model):
    won_share, test = customer_beyond_factors(model)
    return result(
        "H4",
        customer_bands(won_share),
        {
            "customer adds to the other factors": test,
            "won share per customer, other factors equal": won_share.quantile(
                [0.1, 0.25, 0.5, 0.75, 0.9]
            ).round(3),
            "by account group": rates(quotes, "account_group"),
        },
        f"{test.customers:.0f} customers with {MIN_CUSTOMER_QUOTES}+ quotes, other factors equal.",
    )


def h5_part_types(quotes, lines, model):
    return result(
        "H5",
        rates(lines, "part_family"),
        {"by office": breakdown(lines, "part_family", "plant")},
    )


def h6_lines(quotes, lines, model):
    quotes = quotes.assign(lines=line_count(quotes), value=value_band(quotes))
    return result(
        "H6",
        rates(quotes, "lines"),
        {
            "within value band": breakdown(quotes, "lines", "value"),
            "by office": breakdown(quotes, "lines", "plant"),
            "all else equal": all_else_equal(model, "lines"),
        },
    )


def h7_coverage(quotes, lines, model):
    return result(
        "H7",
        pd.DataFrame(),
        note="Not testable: the data holds what we quoted, not what the customer asked for.",
    )


def h8_value(quotes, lines, model):
    quotes = quotes.assign(lines=line_count(quotes), value=value_band(quotes))
    edges = (
        quotes.groupby("value", observed=True).value_eur.agg(["min", "max"]).round(-1)
    )
    return result(
        "H8",
        rates(quotes, "value").join(edges),
        {
            "within line count": breakdown(quotes, "value", "lines"),
            "by office": breakdown(quotes, "value", "plant"),
            "all else equal": all_else_equal(model, "value"),
        },
    )


def h9_relationship(quotes, lines, model):
    dated = quotes[quotes.prior_orders.notna()]
    dated = dated.assign(
        history=history_band(dated.prior_orders), year=dated.creation_date.dt.year
    )
    return result(
        "H9",
        rates(dated, "history"),
        {
            "by year": breakdown(dated, "history", "year"),
            "by classification": rates(
                quotes.fillna({"customer_classification": "not classified"}),
                "customer_classification",
            ),
            "all else equal: history": all_else_equal(model, "history"),
            "all else equal: classification": all_else_equal(model, "classification"),
        },
        "Earlier orders from the same customer before the quote date.",
    )


def h10_handler(quotes, lines, model):
    quotes = quotes.assign(team=quotes.sales_group.str[-1])
    return result(
        "H10",
        breakdown(quotes, "team", "plant"),
        {
            "by key account manager": rates(quotes, "key_account_manager"),
            "all else equal: team": all_else_equal(model, "team"),
            "team adds to office": team_beyond_office(model),
        },
        "No salesperson in the data. Team A vs B within each office, and KAM for classified customers.",
    )


def h11_product_line(quotes, lines, model):
    return result(
        "H11",
        rates(quotes, "product_line"),
        {
            "by office": breakdown(quotes, "product_line", "plant"),
            "all else equal: package (Compressors = the compressor line)": all_else_equal(
                model, "package"
            ),
        },
    )


def h12_combined(quotes, lines, model):
    timed = quotes[quotes.response_days.notna()]
    factors = pd.DataFrame(
        {
            "large": timed.value_eur >= quotes.value_eur.quantile(0.8),
            "many lines": timed.part_lines >= 7,
            "late": timed.response_days > 5,
        }
    )
    combination = factors.apply(
        lambda row: " + ".join(row.index[row]) or "none", axis=1
    )
    timed = timed.assign(
        factors=factors.sum(axis=1),
        combination=combination,
        expected=model["expected"][timed.index],
    )
    steps = ["none", "large", "large + many lines", "large + many lines + late"]
    stacked = (
        timed.groupby("combination")
        .agg(
            n=("outcome", "size"),
            observed=("outcome", "mean"),
            model_adding_up=("expected", "mean"),
        )
        .loc[steps]
        .round(3)
    )
    return result(
        "H12",
        rates(timed, "factors"),
        {
            "by combination": rates(timed, "combination"),
            "one factor at a time": stacked,
            **{
                f"all else equal: {factor}": all_else_equal(model, factor)
                for factor in MODEL_FACTORS
            },
        },
        "Large = top 20% by value, many lines = 7+, late = more than 5 days. Quotes with a request date only.",
    )


def h13_package(quotes, lines, model):
    return result(
        "H13",
        rates(quotes, "service_package"),
        {
            "by product line": breakdown(quotes, "service_package", "product_line"),
            "by office": breakdown(quotes, "service_package", "plant"),
            "all else equal": all_else_equal(model, "package"),
        },
    )


def h14_stock(quotes, lines, model):
    stock_lines = pd.read_csv(TABLE_DIR / "stock_lines.csv")
    table = rates(stock_lines.assign(outcome=stock_lines.won.astype(float)), "stock")
    table["ordered"] = stock_lines.groupby("stock").won.sum()
    return result(
        "H14",
        table,
        note="Part lines quoted in the last month, ordered or rejected, against stock on 15 Nov 2026. Covered = stock at the plant >= quantity.",
    )


def h15_lead_time(quotes, lines, model):
    rejected = lines[lines.result == "rejected"]
    sf_lost = quotes[quotes.sf_stage == "Lost"].fillna({"sf_loss_reason": "empty"})
    return result(
        "H15",
        rejected.rejection_reason.value_counts(normalize=True)
        .round(3)
        .to_frame("share of rejected lines"),
        {
            "Salesforce loss reasons": sf_lost.sf_loss_reason.value_counts(
                normalize=True
            ).round(3),
        },
        "No lead-time field. Only the reason the sales rep entered.",
    )


SF_REASONS = [
    "Budget enquiry only",
    "Withdrawn or dormant",
    "Offer expired",
    "Price",
    "Lead time",
    "Response time",
    "Other",
    "No reason",
]


def sf_reason(lost):
    """One Salesforce reason per lost quote; budget enquiry, then withdrawn or dormant, come first."""
    reason = lost.sf_loss_reason.replace(
        {"Not specified": None, "Duplicate opportunity": "Other"}
    )
    reason = reason.mask(
        lost.sf_stage.isin(["Withdrawn", "Dormant"]), "Withdrawn or dormant"
    )
    reason = reason.mask(
        lost.sf_loss_reason.eq("Budget enquiry only"), "Budget enquiry only"
    )
    return reason.fillna("No reason")


def h16_real_deals(quotes, lines, model):
    lost = quotes[~quotes.won]
    counts = sf_reason(lost).value_counts().reindex(SF_REASONS, fill_value=0)
    return result(
        "H16",
        counts.to_frame("lost quotes").assign(
            share=lambda t: (t["lost quotes"] / len(lost)).round(3)
        ),
        {
            "budget enquiry, withdrawn or dormant": pd.Series(
                {"share of lost quotes": round(counts.iloc[:2].sum() / len(lost), 3)}
            )
        },
        "No reason: no opportunity, or loss reason blank or Not specified.",
    )


TESTS = [
    h1_price,
    h2_discount,
    h3_response,
    h4_customers,
    h5_part_types,
    h6_lines,
    h7_coverage,
    h8_value,
    h9_relationship,
    h10_handler,
    h11_product_line,
    h12_combined,
    h13_package,
    h14_stock,
    h15_lead_time,
    h16_real_deals,
]


def show(evidence):
    print(f"\n{'=' * 100}\n{evidence['id']} {evidence['title']}\n{evidence['note']}")
    print(evidence["table"].to_string())
    for name, check in evidence["checks"].items():
        print(f"\n-- {name}\n{check.to_string()}")


def to_json(frame):
    return json.loads(frame.reset_index().to_json(orient="records"))


def main():
    quotes, lines = load()
    print(
        f"{len(quotes):,} quotes, won share {quotes.outcome.mean():.1%}. {len(lines):,} part lines, ordered {lines.outcome.mean():.1%}"
    )
    model = fit_model(quotes, lines)
    print(f"model: {int(model['fit'].nobs):,} quotes, R2 {model['fit'].rsquared:.3f}")
    evidence = [test(quotes, lines, model) for test in TESTS]
    for item in evidence:
        show(item)
    serialisable = [
        {
            **item,
            "table": to_json(item["table"]),
            "checks": {k: to_json(v) for k, v in item["checks"].items()},
        }
        for item in evidence
    ]
    EVIDENCE_FILE.write_text(json.dumps(serialisable, indent=1))
    print(f"\nwrote {EVIDENCE_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
