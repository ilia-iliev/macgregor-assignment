"""Per-table profile: shape, nulls, cardinality, numeric summaries, top values."""

from pathlib import Path

import pandas as pd

CSV_DIR = Path(__file__).resolve().parent.parent / "csv"
TOP_N = 8
LOW_CARDINALITY = 25

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)


def load(name):
    return pd.read_csv(CSV_DIR / f"{name}.csv", dtype=str, keep_default_na=False)


def column_overview(df):
    numeric = df.apply(pd.to_numeric, errors="coerce")
    return pd.DataFrame(
        {
            "empty": (df == "").sum(),
            "empty_%": ((df == "").mean() * 100).round(1),
            "distinct": df.nunique(),
            "numeric_%": (
                numeric.notna().sum() / (df != "").sum().clip(lower=1) * 100
            ).round(0),
            "example": df.apply(
                lambda c: c[c != ""].iloc[0] if (c != "").any() else ""
            ),
        }
    )


def numeric_summary(df, overview):
    cols = overview.index[
        (overview["numeric_%"] == 100) & (overview["distinct"] > LOW_CARDINALITY)
    ]
    cols = [c for c in cols if not c.endswith(("_id", "_number", "_reference"))]
    if not cols:
        return None
    return (
        df[cols]
        .apply(pd.to_numeric, errors="coerce")
        .describe(percentiles=[0.05, 0.5, 0.95])
        .T.round(2)
    )


def top_values(df, overview):
    cols = overview.index[overview["distinct"] <= LOW_CARDINALITY]
    for col in cols:
        counts = df[col].replace("", "<empty>").value_counts().head(TOP_N)
        print(f"  {col}: " + ", ".join(f"{k}={v}" for k, v in counts.items()))


def profile(name):
    df = load(name)
    print(
        f"\n{'=' * 100}\n{name}: {len(df):,} rows x {df.shape[1]} cols, {df.duplicated().sum()} exact duplicate rows"
    )
    overview = column_overview(df)
    print(overview.to_string())
    summary = numeric_summary(df, overview)
    if summary is not None:
        print("\nNumeric:\n" + summary.to_string())
    print("\nLow-cardinality values:")
    top_values(df, overview)


def main():
    for path in sorted(CSV_DIR.glob("*.csv")):
        profile(path.stem)


if __name__ == "__main__":
    main()
