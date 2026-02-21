"""Financial analysis service — the core value for årsmøtet."""

import polars as pl

from tobb.config import Settings
from tobb.storage.local import (
    load_bronze_json,
    load_parquet,
    parquet_exists,
    save_parquet,
)

# ── Silver layer: clean raw transaction data ──


def build_silver_transactions(settings: Settings, year: int) -> pl.DataFrame:
    raw = load_bronze_json(settings, f"transactions_{year}")
    if not raw:
        return pl.DataFrame()

    df = pl.DataFrame(raw)

    # Parse date: API returns "YYYY-MM-DDT..." or "DD.MM.YYYY"
    if "date" in df.columns:
        df = df.with_columns(
            pl.col("date").str.slice(0, 10).str.to_date("%Y-%m-%d").alias("tx_date")
        )

    # Extract supplier from text field, falling back to supplierName.
    # Text patterns:
    #   "Supplier Name, Betaling Faktura: 12345" → "Supplier Name"
    #   "Avregning fra Klare Finans A/S"         → "Klare Finans A/S"
    #   "Konsernrenter 2025"                     → None (kept as-is in text)
    df = df.with_columns(
        pl.when(
            pl.col("supplierName").cast(pl.String).is_not_null()
            & (pl.col("supplierName").cast(pl.String).str.strip_chars() != "")
            & (pl.col("supplierName").cast(pl.String).str.strip_chars() != "null")
        )
        .then(pl.col("supplierName").cast(pl.String).str.strip_chars())
        .when(pl.col("text").str.contains(", Betaling Faktura:"))
        .then(
            pl.col("text")
            .str.split(", Betaling Faktura:")
            .list.first()
            .str.strip_chars()
        )
        .when(pl.col("text").str.contains(", Betaling:"))
        .then(pl.col("text").str.split(", Betaling:").list.first().str.strip_chars())
        .when(pl.col("text").str.starts_with("Avregning fra "))
        .then(pl.col("text").str.replace("^Avregning fra ", "").str.strip_chars())
        .when(pl.col("text").str.starts_with("Remittert mellomregning"))
        .then(pl.lit("Internoverføring"))
        .otherwise(pl.col("text"))
        .alias("supplier")
    )

    # Classify as income or expense based on balance change direction
    # Positive balance = credit (income), negative = debit (expense)
    # The 'balance' field in the API represents the transaction amount
    if "balance" in df.columns:
        df = df.with_columns(
            pl.col("balance").alias("amount"),
            pl.when(pl.col("balance") >= 0)
            .then(pl.lit("income"))
            .otherwise(pl.lit("expense"))
            .alias("tx_type"),
        )

    keep = [
        c
        for c in ["id", "tx_date", "text", "amount", "supplier", "period", "tx_type"]
        if c in df.columns
    ]
    df = df.select(keep).sort("tx_date")

    save_parquet(settings, "silver", f"transactions_{year}", df)
    return df


def build_silver_invoices(settings: Settings) -> pl.DataFrame:
    """Build silver invoices from imported CSV bronze data."""
    raw = load_bronze_json(settings, "invoices")
    if not raw:
        return pl.DataFrame()

    df = pl.DataFrame(raw)
    save_parquet(settings, "silver", "invoices", df)
    return df


# ── Gold layer analytics ──


def _load_or_build_transactions(settings: Settings, year: int) -> pl.DataFrame:
    name = f"transactions_{year}"
    if parquet_exists(settings, "silver", name):
        return load_parquet(settings, "silver", name)
    return build_silver_transactions(settings, year)


def vendor_spending(settings: Settings, year: int) -> pl.DataFrame:
    """Total spending per vendor/supplier, sorted descending."""
    df = _load_or_build_transactions(settings, year)
    if df.is_empty() or "supplier" not in df.columns:
        return pl.DataFrame()

    expenses = df.filter(pl.col("tx_type") == "expense")
    result = (
        expenses.group_by("supplier")
        .agg(
            pl.col("amount").sum().alias("total"),
            pl.col("amount").count().alias("tx_count"),
        )
        .sort("total")  # most negative = most spent
    )
    save_parquet(settings, "gold", f"vendor_spending_{year}", result)
    return result


def monthly_spending(settings: Settings, year: int) -> pl.DataFrame:
    """Monthly spending totals."""
    df = _load_or_build_transactions(settings, year)
    if df.is_empty() or "tx_date" not in df.columns:
        return pl.DataFrame()

    expenses = df.filter(pl.col("tx_type") == "expense")
    result = (
        expenses.with_columns(pl.col("tx_date").dt.month().alias("month"))
        .group_by("month")
        .agg(
            pl.col("amount").sum().alias("total"),
            pl.col("amount").count().alias("tx_count"),
        )
        .sort("month")
    )
    save_parquet(settings, "gold", f"monthly_spending_{year}", result)
    return result


def recurring_vendors(
    settings: Settings, year: int, min_months: int = 3
) -> pl.DataFrame:
    """Vendors appearing in at least `min_months` distinct months — recurring costs."""
    df = _load_or_build_transactions(settings, year)
    if df.is_empty() or "supplier" not in df.columns:
        return pl.DataFrame()

    expenses = df.filter(pl.col("tx_type") == "expense")
    result = (
        expenses.with_columns(pl.col("tx_date").dt.month().alias("month"))
        .group_by("supplier")
        .agg(
            pl.col("month").n_unique().alias("months_active"),
            pl.col("amount").sum().alias("total"),
            pl.col("amount").count().alias("tx_count"),
        )
        .filter(pl.col("months_active") >= min_months)
        .sort("total")
    )
    save_parquet(settings, "gold", f"recurring_vendors_{year}", result)
    return result


def year_over_year(settings: Settings, year_a: int, year_b: int) -> pl.DataFrame:
    """Compare vendor spending between two years."""
    a = vendor_spending(settings, year_a)
    b = vendor_spending(settings, year_b)
    if a.is_empty() or b.is_empty():
        return pl.DataFrame()

    merged = (
        a.join(b, on="supplier", how="full", suffix="_prev")
        .with_columns(
            (pl.col("total").fill_null(0) - pl.col("total_prev").fill_null(0)).alias(
                "delta"
            ),
        )
        .sort("delta")
    )

    save_parquet(settings, "gold", f"yoy_{year_a}_vs_{year_b}", merged)
    return merged


def budget_projection(settings: Settings, base_year: int) -> pl.DataFrame:
    """Simple carry-forward: project next year monthly costs from base_year."""
    monthly = monthly_spending(settings, base_year)
    if monthly.is_empty():
        return pl.DataFrame()

    projected_year = base_year + 1
    result = monthly.with_columns(
        pl.lit(projected_year).alias("projected_year"),
        pl.col("total").alias("projected_total"),
    )
    save_parquet(settings, "gold", f"projection_{projected_year}", result)
    return result


def balance_trajectory(settings: Settings, year: int) -> pl.DataFrame:
    """Monthly opening/closing balances for the year."""
    df = _load_or_build_transactions(settings, year)
    if df.is_empty() or "tx_date" not in df.columns:
        return pl.DataFrame()

    result = (
        df.with_columns(pl.col("tx_date").dt.month().alias("month"))
        .group_by("month")
        .agg(
            pl.col("amount").sum().alias("net_flow"),
            pl.col("amount")
            .filter(pl.col("tx_type") == "income")
            .sum()
            .alias("income"),
            pl.col("amount")
            .filter(pl.col("tx_type") == "expense")
            .sum()
            .alias("expenses"),
        )
        .sort("month")
    )
    return result


def vendor_intelligence(settings: Settings, year: int | None = None) -> pl.DataFrame:
    """
    Comprehensive vendor analysis from invoices + transactions.
    Shows: vendor name, org number, contact info, services, spending, frequency.
    Use this to identify vendors to cut or replace.
    """
    # Load invoices
    invoices_raw = load_bronze_json(settings, "invoices")
    if not invoices_raw:
        return pl.DataFrame()

    # Extract invoice data
    invoice_records = []
    for item in invoices_raw:
        invoice = item.get("invoice", {})
        supplier = invoice.get("supplier", {})
        if not supplier:
            continue

        invoice_records.append(
            {
                "invoice_id": item.get("id"),
                "invoice_number": invoice.get("number"),
                "invoice_date": invoice.get("date"),
                "amount": invoice.get("amount", 0),
                "description": invoice.get("description", ""),
                "supplier_name": supplier.get("name", "(ukjent)"),
                "supplier_org_no": supplier.get("organizationNumber", ""),
                "supplier_phone": supplier.get("phoneNumber", ""),
                "supplier_email": supplier.get("email", ""),
                "account_number": invoice.get("accountNumber"),
            }
        )

    if not invoice_records:
        return pl.DataFrame()

    df = pl.DataFrame(invoice_records)

    # Parse dates
    df = df.with_columns(
        pl.col("invoice_date")
        .str.slice(0, 10)
        .str.to_date("%Y-%m-%d", strict=False)
        .alias("invoice_date")
    )

    # Filter by year if specified
    if year:
        df = df.filter(pl.col("invoice_date").dt.year() == year)

    # Aggregate by vendor
    vendor_summary = (
        df.group_by("supplier_name")
        .agg(
            [
                pl.col("amount").sum().abs().alias("total_spent"),
                pl.col("invoice_id").count().alias("invoice_count"),
                pl.col("description").str.concat(delimiter=" | ").alias("services"),
                pl.col("supplier_org_no").first().alias("org_no"),
                pl.col("supplier_phone").first().alias("phone"),
                pl.col("supplier_email").first().alias("email"),
                pl.col("invoice_date").min().alias("first_invoice"),
                pl.col("invoice_date").max().alias("last_invoice"),
                pl.col("invoice_date").dt.month().n_unique().alias("months_active"),
                pl.col("amount").mean().abs().alias("avg_invoice_amount"),
            ]
        )
        .with_columns(
            [
                # Categorize vendors
                pl.when(pl.col("months_active") >= 6)
                .then(pl.lit("Recurring"))
                .when(pl.col("invoice_count") == 1)
                .then(pl.lit("One-time"))
                .otherwise(pl.lit("Sporadic"))
                .alias("contract_type"),
            ]
        )
        .sort("total_spent", descending=True)
    )

    # Save for analysis
    suffix = f"_{year}" if year else ""
    save_parquet(settings, "gold", f"vendor_intelligence{suffix}", vendor_summary)

    return vendor_summary
