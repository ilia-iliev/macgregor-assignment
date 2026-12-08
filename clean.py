"""Read the raw extracts from csv/, apply the agreed fixes, write every table to data/clean/."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "csv"
CLEAN_DIR = ROOT / "data" / "clean"
VALIDITY_DAYS = [30, 60, 90]


def load(name):
    return pd.read_csv(RAW_DIR / f"{name}.csv", dtype=str, keep_default_na=False)


def log(table, message, count):
    print(f"{table:<26} {message:<45} {count:>6,}")


def show(label, values):
    for value in values.unique():
        print(f"{'':<28}{label}: {value}")


def drop_exact_duplicates(lines):
    duplicated = lines.duplicated()
    log("sap_quote_lines", "dropped exact duplicate rows", duplicated.sum())
    return lines[~duplicated]


def impute_net_value(lines):
    missing = lines.net_value_eur == ""
    value = pd.to_numeric(lines.net_price_eur) * pd.to_numeric(lines.quantity)
    lines = lines.copy()
    lines.loc[missing, "net_value_eur"] = value[missing].round(2).map("{:.2f}".format)
    log("sap_quote_lines", "imputed net_value_eur = price x quantity", missing.sum())
    return lines


def clear_invalid_creation_date(lines):
    validity = pd.to_datetime(lines.valid_to) - pd.to_datetime(lines.creation_date)
    invalid = ~validity.dt.days.isin(VALIDITY_DAYS)
    lines = lines.copy()
    lines.loc[invalid, "creation_date"] = ""
    log(
        "sap_quote_lines", "cleared creation_date, validity not 30/60/90", invalid.sum()
    )
    log("", "  quotes affected", lines.quotation_number[invalid].nunique())
    return lines


def normalise_name(names):
    return (
        names.str.upper()
        .str.replace(r"[^\w ]", "", regex=True)
        .str.replace(r"\bLIMITED\b", "LTD", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def match_exact(lines, customers):
    return lines.customer_name.map(customers.set_index("customer_name").sap_customer_id)


def match_normalised(lines, customers):
    normalised = normalise_name(customers.customer_name)
    unique = ~normalised.duplicated(keep=False)
    lookup = pd.Series(
        customers.sap_customer_id[unique].values, index=normalised[unique]
    )
    return normalise_name(lines.customer_name).map(lookup)


def match_ship_manager(lines, customers):
    """Settle names that normalise to several customers: take the manager of the quoted ship."""
    imo = (
        lines.imo_number.replace("", None)
        .groupby(lines.quotation_number)
        .transform("first")
    )
    manager = imo.map(load("vessels").set_index("imo_number").ship_manager)
    same_name = normalise_name(manager.fillna("")) == normalise_name(
        lines.customer_name
    )
    return manager.map(customers.set_index("customer_name").sap_customer_id).where(
        same_name
    )


def add_customer_id(lines):
    customers = load("customers")
    customer_id = pd.Series(pd.NA, index=lines.index, dtype="object")
    for step in [match_exact, match_normalised, match_ship_manager]:
        match = step(lines, customers)
        matched = customer_id.isna() & match.notna()
        customer_id = customer_id.fillna(match)
        log(
            "sap_quote_lines",
            f"customer matched: {step.__name__}",
            lines.quotation_number[matched].nunique(),
        )
    unmatched = customer_id.isna()
    log("", "  quotes left unmatched", lines.quotation_number[unmatched].nunique())
    show("unmatched", lines.customer_name[unmatched])
    lines = lines.copy()
    lines.insert(
        lines.columns.get_loc("customer_name") + 1,
        "sap_customer_id",
        customer_id.fillna(""),
    )
    return lines


def clear_close_before_create(opportunities):
    close = pd.to_datetime(opportunities.close_date.replace("", None))
    invalid = close < pd.to_datetime(opportunities.created_date)
    opportunities = opportunities.copy()
    opportunities.loc[invalid, "close_date"] = ""
    log(
        "salesforce_opportunities",
        "cleared close_date before created_date",
        invalid.sum(),
    )
    return opportunities


def extract_quote_reference(opportunities):
    """Keep only the 8-digit SAP quote number: Q-21100504, 21100504 rev 2 -> 21100504."""
    reference = opportunities.sap_quote_reference
    number = reference.str.extract(r"(?<!\d)(\d{8})(?!\d)", expand=False)
    reduced = number.notna() & (number != reference)
    unparsed = (reference != "") & number.isna()
    log(
        "salesforce_opportunities",
        "reduced sap_quote_reference to 8 digits",
        reduced.sum(),
    )
    log("", "  left as is, no 8-digit number", unparsed.sum())
    show("check by hand", reference[unparsed])
    return opportunities.assign(sap_quote_reference=number.fillna(reference))


def trim_descriptions(parts):
    untrimmed = parts.description != parts.description.str.strip()
    parts = parts.assign(description=parts.description.str.strip())
    log("plm_parts", "trimmed description whitespace", untrimmed.sum())
    return parts


FIXES = {
    "sap_quote_lines": [
        drop_exact_duplicates,
        impute_net_value,
        clear_invalid_creation_date,
        add_customer_id,
    ],
    "salesforce_opportunities": [clear_close_before_create, extract_quote_reference],
    "plm_parts": [trim_descriptions],
}


def clean(name):
    df = load(name)
    for fix in FIXES.get(name, []):
        df = fix(df)
    return df


def main():
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for path in sorted(RAW_DIR.glob("*.csv")):
        clean(path.stem).to_csv(CLEAN_DIR / path.name, index=False)
    print(
        f"\nwrote {len(list(RAW_DIR.glob('*.csv')))} tables to {CLEAN_DIR.relative_to(ROOT)}/"
    )


if __name__ == "__main__":
    main()
