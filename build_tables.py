"""Build the analysis tables from data/clean/: one row per quote, one row per part line."""

from pathlib import Path

import numpy as np
import pandas as pd

from clean import log

ROOT = Path(__file__).resolve().parent
CLEAN_DIR = ROOT / "data" / "clean"
TABLE_DIR = ROOT / "data" / "analysis"
# stock snapshot; last SF opportunity 2026-11-10
EXTRACT_DATE = pd.Timestamp("2026-11-15")
ORDER_DAYS = 66  # 99% of orders arrive within 66 days of the quote
LAST_SETTLED = EXTRACT_DATE - pd.Timedelta(days=ORDER_DAYS)
CHARGES = ["FREIGHT", "HANDLING", "DOC"]
CLOSED_STAGES = ["Won", "Order received", "Billed", "Lost", "Withdrawn", "Dormant"]


def load(name):
    return pd.read_csv(CLEAN_DIR / f"{name}.csv", dtype=str, keep_default_na=False)


def to_number(column):
    return pd.to_numeric(column.replace("", None))


def to_date(column):
    return pd.to_datetime(column.replace("", None))


def sap_lines():
    lines = load("sap_quote_lines").replace(
        {"sap_customer_id": {"": None}, "imo_number": {"": None}}
    )
    for col in ["quantity", "net_price_eur", "net_value_eur", "list_price_eur"]:
        lines[col] = to_number(lines[col])
    for col in [
        "creation_date",
        "valid_to",
        "customer_request_date",
        "sales_order_date",
    ]:
        lines[col] = to_date(lines[col])
    return lines.assign(
        won=lines.sales_order_number != "", charge=lines.material_number.isin(CHARGES)
    )


def drop_recent(lines):
    """Quotes created in the last 66 days before the extract may still get an order."""
    recent = lines.creation_date > LAST_SETTLED
    log(
        "quotes",
        f"dropped, created after {LAST_SETTLED.date()}",
        lines.quotation_number[recent].nunique(),
    )
    return lines[~recent]


def stock_at_plant():
    stock = load("stock")
    return stock.assign(in_stock=to_number(stock.unrestricted_qty) > 0)[
        ["material_number", "plant", "in_stock"]
    ]


def line_table(lines):
    parts = lines[~lines.charge]
    plm = load("plm_parts")[
        ["part_number", "part_family", "product_line", "lifecycle_status"]
    ]
    parts = parts.merge(
        plm, left_on="material_number", right_on="part_number", how="left"
    )
    parts = parts.merge(stock_at_plant(), on=["material_number", "plant"], how="left")
    typical_price = parts.groupby("material_number").net_price_eur.transform("median")
    result = np.select(
        [parts.won, parts.rejection_reason != ""], ["ordered", "rejected"], "no answer"
    )
    parts = parts.assign(
        in_stock=parts.in_stock.fillna(False).astype(bool),
        superseded=parts.lifecycle_status == "Superseded",
        relative_price=(parts.net_price_eur / typical_price).round(3),
        result=result,
    )
    log("lines", "part lines (charges removed)", len(parts))
    return parts[
        [
            "quotation_number",
            "line_item",
            "material_number",
            "part_family",
            "product_line",
            "superseded",
            "plant",
            "sales_group",
            "quantity",
            "net_price_eur",
            "net_value_eur",
            "list_price_eur",
            "relative_price",
            "in_stock",
            "result",
            "rejection_reason",
            "won",
        ]
    ]


def sap_quotes(lines, parts):
    won_value = lines.net_value_eur.where(lines.won, 0)
    quotes = (
        lines.assign(won_value=won_value)
        .groupby("quotation_number")
        .agg(
            creation_date=("creation_date", "first"),
            customer_request_date=("customer_request_date", "first"),
            sap_customer_id=("sap_customer_id", "first"),
            plant=("plant", "first"),
            sales_group=("sales_group", lambda s: s.mode().iloc[0]),
            service_package=("service_package", "first"),
            imo_number=("imo_number", "first"),
            value_eur=("net_value_eur", "sum"),
            won_value_eur=("won_value", "sum"),
            won=("won", "any"),
            first_order_date=("sales_order_date", "min"),
        )
    )
    part_stats = parts.groupby("quotation_number").agg(
        product_line=("product_line", "first"),
        part_lines=("line_item", "size"),
        part_families=("part_family", "nunique"),
    )
    quotes = quotes.join(part_stats)
    response_days = (quotes.creation_date - quotes.customer_request_date).dt.days
    return quotes.assign(
        value_eur=quotes.value_eur.round(2),
        won_value_eur=quotes.won_value_eur.round(2),
        won_share=(quotes.won_value_eur / quotes.value_eur).round(4),
        response_days=response_days.astype("Int64"),
    )


def add_customer_details(quotes):
    customers = load("customers").set_index("sap_customer_id")[
        ["customer_name", "account_group"]
    ]
    classification = load("account_classification").set_index("sap_customer_id")
    vessels = load("vessels").set_index("imo_number")[["ship_type"]]
    return (
        quotes.join(customers, on="sap_customer_id")
        .join(
            classification[["customer_classification", "key_account_manager"]],
            on="sap_customer_id",
        )
        .join(vessels, on="imo_number")
    )


def count_before(events, moments):
    """For each moment, how many events happened strictly before it."""
    return np.searchsorted(np.sort(events.dropna().values), moments.values, side="left")


def add_customer_history(quotes):
    """Earlier quotes and orders from the same customer. Unknown when the quote date is unknown."""
    dated = quotes[quotes.creation_date.notna() & quotes.sap_customer_id.notna()]
    history = pd.DataFrame(
        index=dated.index, columns=["prior_quotes", "prior_orders"], dtype="Int64"
    )
    for _, customer in dated.groupby("sap_customer_id"):
        history.loc[customer.index, "prior_quotes"] = count_before(
            customer.creation_date, customer.creation_date
        )
        history.loc[customer.index, "prior_orders"] = count_before(
            customer.first_order_date, customer.creation_date
        )
    return quotes.join(history)


def opportunity_per_quote():
    """One Salesforce opportunity per SAP quote: drop the side marked duplicate, else keep closed, then newest."""
    opps = load("salesforce_opportunities")
    opps = opps[opps.sap_quote_reference != ""]
    shared = opps.sap_quote_reference.duplicated(keep=False)
    marked = shared & (opps.loss_reason == "Duplicate opportunity")
    log("opportunities", "dropped, marked duplicate of another", marked.sum())
    opps = opps[~marked].assign(closed=lambda d: d.stage.isin(CLOSED_STAGES))
    opps = opps.sort_values(["closed", "created_date"])
    newest = ~opps.sap_quote_reference.duplicated(keep="last")
    log("opportunities", "dropped, older or open side of a pair", (~newest).sum())
    columns = ["opportunity_id", "stage", "loss_reason"]
    return opps[newest].set_index("sap_quote_reference")[columns].add_prefix("sf_")


def quote_table(lines, parts):
    quotes = add_customer_history(add_customer_details(sap_quotes(lines, parts)))
    quotes = quotes.join(opportunity_per_quote())
    log("quotes", "quotes", len(quotes))
    log("", "  with a Salesforce opportunity", quotes.sf_opportunity_id.notna().sum())
    return quotes.drop(columns="first_order_date")


def main():
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    lines = drop_recent(sap_lines())
    parts = line_table(lines)
    quotes = quote_table(lines, parts)
    parts.to_csv(TABLE_DIR / "lines.csv", index=False)
    quotes.to_csv(TABLE_DIR / "quotes.csv")
    print(f"\nwrote lines.csv and quotes.csv to {TABLE_DIR.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
