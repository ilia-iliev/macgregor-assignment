"""Group rates and the regression model behind the "all else equal" estimates."""

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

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
        ["≤ −10%", "−10 to −3%", "±3%", "+3 to +10%", "> +10%"],
    )


def response_band(days):
    return bins(days, [-1, 1, 3, 5, 10, np.inf], ["0-1", "2-3", "4-5", "6-10", "11+"])


def history_band(prior_orders):
    return bins(
        prior_orders,
        [-1, 0, 5, 20, 50, np.inf],
        ["0", "1-5", "6-20", "21-50", "51+"],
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


def line_count(quotes):
    return bins(
        quotes.part_lines, [0, 1, 3, 6, 10, np.inf], ["1", "2-3", "4-6", "7-10", "11+"]
    )


def value_band(quotes):
    return pd.qcut(
        quotes.value_eur,
        5,
        labels=["Lowest 20%", "20-40%", "40-60%", "60-80%", "Top 20%"],
    )
