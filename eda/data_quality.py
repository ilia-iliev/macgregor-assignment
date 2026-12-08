"""Cross-table checks: key integrity, join coverage, consistency and outcome definitions."""

from pathlib import Path

import pandas as pd

CSV_DIR = Path(__file__).resolve().parent.parent / "csv"
CHARGES = {"FREIGHT", "HANDLING", "DOC"}

pd.set_option("display.width", 200)


def load(name):
    return pd.read_csv(CSV_DIR / f"{name}.csv", dtype=str, keep_default_na=False)


def quote_reference(ref):
    return ref.str.extract(r"(\d{8})", expand=False).fillna("")


def section(title):
    print(f"\n{'=' * 100}\n{title}")


def share(mask):
    return f"{mask.sum():,} / {len(mask):,} ({mask.mean():.1%})"


def counts(series, n=15):
    return series.replace("", "<empty>").value_counts().head(n).to_string()


def check_quote_lines(lines):
    section("SAP quote lines: keys and duplicates")
    key_dupes = lines.duplicated(["quotation_number", "line_item"], keep=False)
    print("rows sharing (quote, line_item):", share(key_dupes))
    print("of which exact duplicates:", lines[key_dupes].duplicated(keep=False).sum())
    print(
        "quote numbers (sample):",
        lines.quotation_number.str.len().value_counts().to_dict(),
    )

    section("SAP quote lines: values")
    qty = pd.to_numeric(lines.quantity)
    price = pd.to_numeric(lines.net_price_eur)
    value = pd.to_numeric(lines.net_value_eur, errors="coerce")
    has_value = value.notna()
    mismatch = (value - price * qty).abs() > 0.02
    print("net_value present:", share(has_value))
    print("net_value != price*qty where present:", share(mismatch[has_value]))
    nonnum = lines.material_number[~lines.material_number.str.isdigit()]
    print("non-numeric material numbers:\n" + counts(nonnum))
    print("charge lines:", share(lines.material_number.isin(CHARGES)))

    section("SAP quote lines: list price vs net price (discount)")
    lp = pd.to_numeric(lines.list_price_eur, errors="coerce")
    disc = 1 - price / lp
    print("list price present:", share(lp.notna()))
    print(disc.describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95]).round(3).to_string())
    print("net > list (negative discount):", share(disc[lp.notna()] < 0))


def check_quote_level(lines):
    section("Quote-level consistency (fields that should be constant per quote)")
    per_quote = lines.groupby("quotation_number")
    for col in [
        "creation_date",
        "customer_name",
        "imo_number",
        "plant",
        "sales_group",
        "service_package",
        "customer_request_date",
        "valid_to",
        "open_flag",
    ]:
        varying = per_quote[col].nunique(dropna=False) > 1
        print(f"  {col:<22} varies within quote: {share(varying)}")

    quotes = per_quote.agg(
        lines=("line_item", "size"),
        creation=("creation_date", "first"),
        valid_to=("valid_to", "first"),
        request=("customer_request_date", "first"),
        ordered_lines=("sales_order_number", lambda s: (s != "").sum()),
        rejected_lines=("rejection_reason", lambda s: (s != "").sum()),
        open_lines=("open_flag", lambda s: (s == "Open").sum()),
    )
    print(
        "\nlines per quote:\n"
        + quotes.lines.describe(percentiles=[0.5, 0.9, 0.99]).round(1).to_string()
    )

    creation = pd.to_datetime(quotes.creation)
    print("\ncreation range:", creation.min().date(), "->", creation.max().date())
    print("quotes per year:", creation.dt.year.value_counts().sort_index().to_dict())
    validity = (pd.to_datetime(quotes.valid_to) - creation).dt.days
    print("validity days:", validity.value_counts().head(8).to_dict())

    request = pd.to_datetime(quotes.request.replace("", None))
    response = (creation - request).dt.days
    print("\nrequest date logged:", share(request.notna()))
    print(
        "response days (creation - request):\n"
        + response.describe(percentiles=[0.05, 0.5, 0.95]).round(1).to_string()
    )
    print("negative response days:", (response < 0).sum())

    section("SAP-side outcome per quote (order lines vs rejection codes)")
    outcome = pd.Series("mixed", index=quotes.index)
    outcome[quotes.ordered_lines == quotes.lines] = "all lines ordered"
    outcome[(quotes.ordered_lines > 0) & (quotes.ordered_lines < quotes.lines)] = (
        "partly ordered"
    )
    outcome[(quotes.ordered_lines == 0) & (quotes.rejected_lines == quotes.lines)] = (
        "all rejected"
    )
    outcome[(quotes.ordered_lines == 0) & (quotes.rejected_lines == 0)] = (
        "no order, no rejection"
    )
    print(counts(outcome))
    return quotes, outcome


def check_order_dates(lines):
    section("Sales orders")
    ordered = lines[lines.sales_order_number != ""]
    lag = (
        pd.to_datetime(ordered.sales_order_date) - pd.to_datetime(ordered.creation_date)
    ).dt.days
    print(
        "order lag days:\n"
        + lag.describe(percentiles=[0.05, 0.5, 0.95]).round(1).to_string()
    )
    print("order before quote:", (lag < 0).sum())
    print("ordered AND rejection code:", share(ordered.rejection_reason != ""))
    ratio = pd.to_numeric(ordered.sales_order_value_eur) / pd.to_numeric(
        ordered.net_value_eur, errors="coerce"
    )
    print(
        "order value / quote value:\n"
        + ratio.describe(percentiles=[0.05, 0.5, 0.95]).round(3).to_string()
    )
    print(
        "order number pattern = '3' + quote number:",
        share(ordered.sales_order_number == "3" + ordered.quotation_number),
    )


def check_customers(lines, customers, crm, classification):
    section("SAP customer_name on quotes -> customers.csv")
    names = lines.drop_duplicates("quotation_number").customer_name
    exact = names.isin(customers.customer_name)
    print("quotes with exact name match:", share(exact))
    print("unmatched names (sample):", names[~exact].value_counts().head(10).to_dict())
    normalized = names.str.lower().str.strip().str.replace(r"\s+", " ", regex=True)
    master = customers.customer_name.str.lower().str.strip()
    print("quotes matching after lower/strip:", share(normalized.isin(master)))

    section("Salesforce accounts -> SAP customers")
    linked = crm.sap_customer_id != ""
    print("crm accounts with sap id:", share(linked))
    print(
        "sap ids found in customers:",
        share(crm.sap_customer_id[linked].isin(customers.sap_customer_id)),
    )
    print(
        "sap ids shared by >1 crm account:",
        crm.sap_customer_id[linked].duplicated(keep=False).sum(),
    )
    print(
        "duplicate account names in crm:",
        crm.account_name[crm.account_name.duplicated(keep=False)].tolist(),
    )
    print(
        "classified customers in customers.csv:",
        share(classification.sap_customer_id.isin(customers.sap_customer_id)),
    )


def check_parts(lines, parts, stock):
    section("Material numbers -> PLM and stock")
    materials = lines.material_number[~lines.material_number.isin(CHARGES)]
    in_plm = materials.isin(parts.part_number)
    print("part lines found in PLM:", share(in_plm))
    print("not in PLM (sample):", materials[~in_plm].value_counts().head(8).to_dict())
    superseded = parts.part_number[parts.lifecycle_status == "Superseded"]
    print(
        "part lines quoted on a superseded number:", share(materials.isin(superseded))
    )
    print(
        "superseded_by found in PLM:",
        share(parts.superseded_by[parts.superseded_by != ""].isin(parts.part_number)),
    )
    print(
        "superseded without successor:",
        ((parts.lifecycle_status == "Superseded") & (parts.superseded_by == "")).sum(),
    )
    pairs = lines.loc[
        ~lines.material_number.isin(CHARGES), ["material_number", "plant"]
    ]
    in_stock_table = pairs.merge(
        stock, on=["material_number", "plant"], how="left"
    ).unrestricted_qty.notna()
    print("part lines with a stock row for (material, plant):", share(in_stock_table))
    print("stock rows with qty 0:", share(stock.unrestricted_qty == "0"))


def check_vessels(lines, vessels, customers):
    section("IMO numbers -> vessels")
    imos = lines.drop_duplicates("quotation_number").imo_number
    filled = imos != ""
    print("quotes with IMO:", share(filled))
    print("IMO found in registry:", share(imos[filled].isin(vessels.imo_number)))
    print(
        "IMO not in registry (sample):",
        imos[filled & ~imos.isin(vessels.imo_number)].value_counts().head(5).to_dict(),
    )
    print(
        "ship_manager found in customers:",
        share(vessels.ship_manager.isin(customers.customer_name)),
    )


def check_opportunities(lines, opps):
    section("Salesforce opportunities")
    print("stage:\n" + counts(opps.stage))
    print(
        "\nloss_reason by stage:\n"
        + pd.crosstab(opps.stage, opps.loss_reason.replace("", "<empty>")).to_string()
    )

    section("Salesforce sap_quote_reference -> SAP quotes")
    ref = opps.sap_quote_reference
    print("reference filled:", share(ref != ""))
    odd = ref[(ref != "") & ~ref.str.fullmatch(r"\d{8}")]
    print("non 8-digit references (sample):", odd.value_counts().head(12).to_dict())
    quote_ids = set(lines.quotation_number)
    cleaned = quote_reference(ref)
    print("raw reference in SAP:", share(ref.isin(quote_ids)))
    print("extracted 8-digit reference in SAP:", share(cleaned.isin(quote_ids)))
    matched = cleaned[cleaned.isin(quote_ids)]
    print(
        "SAP quotes referenced by >1 opportunity:",
        matched.duplicated(keep=False).sum(),
        "opps on",
        matched[matched.duplicated(keep=False)].nunique(),
        "quotes",
    )
    print(
        "SAP quotes with at least one opportunity:",
        share(pd.Series(sorted(quote_ids)).isin(set(matched))),
    )


def check_outcome_agreement(opps, quotes, sap_outcome):
    section("Salesforce stage vs SAP outcome (quotes with exactly one opportunity)")
    cleaned = quote_reference(opps.sap_quote_reference)
    single = opps.assign(q=cleaned)[lambda d: d.q.isin(quotes.index)].drop_duplicates(
        "q", keep=False
    )
    joined = single.set_index("q").join(sap_outcome.rename("sap_outcome"))
    print(pd.crosstab(joined.stage, joined.sap_outcome, margins=True).to_string())


def main():
    lines = load("sap_quote_lines")
    opps = load("salesforce_opportunities")
    check_quote_lines(lines)
    quotes, sap_outcome = check_quote_level(lines)
    check_order_dates(lines)
    check_customers(
        lines, load("customers"), load("crm_accounts"), load("account_classification")
    )
    check_parts(lines, load("plm_parts"), load("stock"))
    check_vessels(lines, load("vessels"), load("customers"))
    check_opportunities(lines, opps)
    check_outcome_agreement(opps, quotes, sap_outcome)


if __name__ == "__main__":
    main()
