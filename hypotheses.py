"""Test each hypothesis on the tables in data/analysis/. Prints the evidence and writes data/evidence.json.

The outcome is the won share: ordered value / quoted value for a quote (partly won counts in part),
ordered or not for a part line.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parent
TABLE_DIR = ROOT / "data" / "analysis"
EVIDENCE_FILE = ROOT / "data" / "evidence.json"
MIN_GROUP = 30  # smaller groups are left out of breakdowns
Z = 1.96  # 95% interval
MIN_CUSTOMER_QUOTES = 20
MODEL_FACTORS = [
    "price",
    "value",
    "lines",
    "response",
    "history",
    "classification",
    "package",
    "team",
]

pd.set_option("display.width", 200)


def load():
    quotes = pd.read_csv(TABLE_DIR / "quotes.csv", parse_dates=["creation_date"])
    lines = pd.read_csv(TABLE_DIR / "lines.csv")
    return quotes.assign(outcome=quotes.won_share), lines.assign(
        outcome=lines.won.astype(float)
    )


def rates(df, by):
    """Won share per group, with its 95% interval."""
    groups = df.groupby(by, observed=True).outcome
    table = pd.DataFrame({"n": groups.size(), "rate": groups.mean()})
    half = Z * groups.std() / np.sqrt(table.n)
    table["low"], table["high"] = table.rate - half, table.rate + half
    return table.round(3)


def breakdown(df, by, across):
    """Won share per group within each value of `across`; small cells left empty."""
    groups = df.groupby([across, by], observed=True).outcome
    rate = groups.mean().where(groups.size() >= MIN_GROUP)
    return rate.unstack(by).round(3)


def bins(values, edges, labels):
    return pd.cut(values, edges, labels=labels)


def price_band(relative_price):
    return bins(
        relative_price,
        [0, 0.9, 0.97, 1.03, 1.1, np.inf],
        ["≥10% below median", "3-10% below", "within 3%", "3-10% above", "≥10% above"],
    )


def response_band(days):
    return bins(
        days, [-1, 1, 3, 5, 10, np.inf], ["0-1 days", "2-3", "4-5", "6-10", "11+"]
    )


def history_band(prior_orders):
    return bins(
        prior_orders,
        [-1, 0, 5, 20, 50, np.inf],
        ["no orders", "1-5", "6-20", "21-50", "51+"],
    )


def with_missing(band, label):
    return band.cat.add_categories(label).fillna(label)


def model_data(quotes, lines):
    price = quotes.quotation_number.map(
        lines.groupby("quotation_number").relative_price.mean()
    )
    return pd.DataFrame(
        {
            "outcome": quotes.outcome,
            "price": price_band(price),
            "value": value_band(quotes),
            "lines": line_count(quotes),
            "response": with_missing(response_band(quotes.response_days), "not logged"),
            "history": with_missing(history_band(quotes.prior_orders), "unknown"),
            "classification": quotes.customer_classification.fillna("not classified"),
            "package": quotes.service_package,
            "team": quotes.sales_group,
            "team_letter": quotes.sales_group.str[-1],
            "office": quotes.plant,
            "customer": quotes.customer_name,
        }
    )


def terms(factors):
    return [f"C({factor})" for factor in factors]


def regress(data, model_terms):
    """Linear regression of won share, with robust standard errors (the outcome is bounded 0-1)."""
    return smf.ols("outcome ~ " + " + ".join(model_terms), data).fit(cov_type="HC1")


def fit_model(quotes, lines):
    data = model_data(quotes, lines)
    fit = regress(data, terms(MODEL_FACTORS))
    return {"fit": fit, "data": data, "expected": fit.predict(data)}


def wald(fit, term):
    """Robust Wald test that every level of a term adds nothing."""
    test = fit.wald_test_terms(scalar=True).table.loc[term]
    return {
        "chi2": round(test.statistic, 1),
        "terms": test.df_constraint,
        "p": float(f"{test.pvalue:.2g}"),
    }


def team_beyond_office(model):
    """Within an office, does team A vs team B change the won share?"""
    others = terms([f for f in MODEL_FACTORS if f != "team"])
    within = "C(office):C(team_letter)"
    fit = regress(model["data"], others + ["C(office)", within])
    return pd.Series(wald(fit, within))


def customer_beyond_factors(model):
    """Does the customer change the won share once the other factors are equal?
    Account class is left out: each customer has exactly one, so the two can't be separated."""
    data = model["data"]
    counts = data.customer.value_counts()
    data = data[data.customer.isin(counts[counts >= MIN_CUSTOMER_QUOTES].index)]
    others = terms([f for f in MODEL_FACTORS if f != "classification"])
    fit = regress(data, others + ["C(customer)"])
    effects = pd.concat(
        [fit.params.filter(like="C(customer)"), pd.Series([0.0])]
    )  # the reference customer is 0
    won_share = effects - effects.mean() + data.outcome.mean()
    test = {
        "customers": data.customer.nunique(),
        "quotes": len(data),
        **wald(fit, "C(customer)"),
        "R2 without customer": round(regress(data, others).rsquared, 3),
        "R2 with customer": round(fit.rsquared, 3),
    }
    return won_share, pd.Series(test)


def all_else_equal(model, factor):
    """Win rate per level of one factor if every quote had that level, everything else as it is."""
    data = model["data"]
    levels = data[factor].astype("category").cat.categories
    adjusted = {
        level: model["fit"].predict(data.assign(**{factor: level})).mean()
        for level in levels
    }
    groups = data.groupby(factor, observed=True).outcome
    return pd.DataFrame(
        {
            "n": groups.size(),
            "raw": groups.mean(),
            "all else equal": pd.Series(adjusted),
        }
    ).round(3)


def result(hid, title, table, checks=None, note=""):
    return {
        "id": hid,
        "title": title,
        "table": table,
        "checks": checks or {},
        "note": note,
    }


def h1_price(quotes, lines, model):
    lines = lines.assign(price=price_band(lines.relative_price))
    rejected = lines[lines.result == "rejected"]
    return result(
        "H1",
        "Our prices are too high",
        rates(lines, "price"),
        {
            "by part family": breakdown(lines, "price", "part_family"),
            "by office": breakdown(lines, "price", "plant"),
            "all else equal (quote level)": all_else_equal(model, "price"),
            "stated reason of rejected lines": rejected.rejection_reason.value_counts(
                normalize=True
            ).round(3),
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
            [
                "above list",
                "0-5% below list",
                "5-10% below",
                "10-15% below",
                "≥15% below",
            ],
        ),
        revenue=listed.outcome * paid,
    )
    table = rates(listed, "discount")
    revenue = listed.groupby("discount", observed=True).revenue.mean().round(3)
    list_vs_median = listed.relative_price / paid
    return result(
        "H2",
        "We don't give enough discount",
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
        "Our quotes go out too late",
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
        "Some customers simply favour other suppliers",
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
        "Some types of parts are easier for others to supply",
        rates(lines, "part_family"),
        {"by office": breakdown(lines, "part_family", "plant")},
    )


def line_count(quotes):
    return bins(
        quotes.part_lines, [0, 1, 3, 6, 10, np.inf], ["1", "2-3", "4-6", "7-10", "11+"]
    )


def value_band(quotes):
    return pd.qcut(
        quotes.value_eur,
        5,
        labels=["lowest 20%", "20-40%", "40-60%", "60-80%", "top 20%"],
    )


def h6_lines(quotes, lines, model):
    quotes = quotes.assign(lines=line_count(quotes), value=value_band(quotes))
    return result(
        "H6",
        "Quotes with many lines are harder to win",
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
        "Customers want more of the ship covered than we offer",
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
        "Big quotes are won less often",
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
        "Customers who know us well buy more often",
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
        "It depends on who handles the quote",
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
        "Some product lines are harder to win than others",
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
        "Losses come from several things at once",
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
        "How the offer is packaged changes the result",
        rates(quotes, "service_package"),
        {
            "by product line": breakdown(quotes, "service_package", "product_line"),
            "by office": breakdown(quotes, "service_package", "plant"),
            "all else equal": all_else_equal(model, "package"),
        },
    )


def h14_stock(quotes, lines, model):
    return result(
        "H14",
        "Parts we must buy in lose more than parts on the shelf",
        rates(lines, "in_stock"),
        {
            "by part family": breakdown(lines, "in_stock", "part_family"),
            "by office": breakdown(lines, "in_stock", "plant"),
        },
        "Stock from the 15 Nov 2026 snapshot, after the quotes were sent.",
    )


def h15_lead_time(quotes, lines, model):
    rejected = lines[lines.result == "rejected"]
    sf_lost = quotes[quotes.sf_stage == "Lost"].fillna({"sf_loss_reason": "empty"})
    return result(
        "H15",
        "Long lead times lose orders",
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
        "Many lost quotes were never real deals",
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
