"""Pipeline orchestration for data engineering workflows.

Use these functions for programmatic access instead of CLI commands.
Designed for scheduled jobs, incremental updates, and BI tool integration.
"""

from datetime import date, datetime
from pathlib import Path

import polars as pl
from rich.console import Console

from tobb.config import Settings
from tobb.services.finance import (
    balance_trajectory,
    build_silver_transactions,
    vendor_intelligence,
    vendor_spending,
)
from tobb.services.sync import sync_invoices, sync_transactions, sync_units
from tobb.storage.local import (
    bronze_exists,
    save_parquet,
)

console = Console()


def incremental_update(
    settings: Settings,
    current_year: int | None = None,
    current_month: int | None = None,
    rebuild_analytics: bool = True,
) -> dict[str, int]:
    """
    Incremental data pipeline — only sync what changed.

    Strategy:
    - Sync only current month transactions (past months don't change)
    - Re-sync all invoices (cheap, idempotent, needed for new invoices)
    - Rebuild silver/gold analytics for current year only
    - Suitable for daily/weekly scheduled runs

    Args:
        settings: Configuration
        current_year: Year to sync (default: current year)
        current_month: Month to sync (default: current month)
        rebuild_analytics: If True, rebuild silver/gold layers (default: True)

    Returns:
        Dict with counts: {"units": int, "transactions": int, "invoices": int}
    """
    if current_year is None:
        current_year = date.today().year
    if current_month is None:
        current_month = date.today().month

    console.print(
        f"[bold blue]Incremental update for {current_year}-{current_month:02d}[/bold blue]\n"
    )

    results = {}

    # Units (cheap, always sync)
    results["units"] = sync_units(settings)

    # Current month transactions only
    console.print("\n[bold]Syncing transactions for current month...[/bold]")
    results["transactions"] = sync_transactions(
        settings, current_year, months=range(current_month, current_month + 1)
    )

    # All invoices (needed for vendor intelligence)
    console.print()
    results["invoices"] = sync_invoices(settings, scope="All")

    # Rebuild analytics for current year
    if rebuild_analytics:
        console.print(f"\n[bold]Rebuilding analytics for {current_year}...[/bold]")
        _rebuild_analytics_for_year(settings, current_year)

    console.print("\n[bold green]✓ Incremental update complete[/bold green]")
    return results


def full_refresh(
    settings: Settings,
    start_year: int = 2016,
    end_year: int | None = None,
) -> dict[str, int]:
    """
    Full data refresh — sync everything from scratch.

    Use this for:
    - Initial setup
    - Monthly full refresh to catch any API corrections
    - After data corruption or schema changes

    Args:
        settings: Configuration
        start_year: First year to sync (default: 2016, condo built)
        end_year: Last year to sync (default: current year)

    Returns:
        Dict with counts: {"units": int, "transactions": int, "invoices": int}
    """
    if end_year is None:
        end_year = date.today().year

    console.print(f"[bold blue]Full refresh: {start_year}-{end_year}[/bold blue]\n")

    results = {}

    # Sync units
    results["units"] = sync_units(settings)

    # Sync all transactions for all years
    console.print(
        f"\n[bold]Syncing all transactions ({start_year}-{end_year})...[/bold]"
    )
    total_transactions = 0
    for year in range(start_year, end_year + 1):
        count = sync_transactions(settings, year)
        total_transactions += count
    results["transactions"] = total_transactions

    # Sync all invoices
    console.print()
    results["invoices"] = sync_invoices(settings, scope="All")

    # Rebuild all analytics
    console.print("\n[bold]Rebuilding all analytics...[/bold]")
    for year in range(start_year, end_year + 1):
        _rebuild_analytics_for_year(settings, year)

    console.print("\n[bold green]✓ Full refresh complete[/bold green]")
    return results


def export_reports(
    settings: Settings,
    year: int | None = None,
    output_dir: Path | str | None = None,
    formats: list[str] | None = None,
) -> dict[str, list[Path]]:
    """
    Export analytics to BI-friendly formats.

    Exports:
    - vendor_intelligence_{year}.{csv,parquet}
    - balance_trajectory_{year}.{csv,parquet}
    - top_vendors_{year}.{csv,parquet}

    Args:
        settings: Configuration
        year: Year to export (default: current year)
        output_dir: Export directory (default: {data_dir}/exports)
        formats: Export formats (default: ["csv", "parquet"])

    Returns:
        Dict mapping report name to list of exported file paths
    """
    if year is None:
        year = date.today().year
    if formats is None:
        formats = ["csv", "parquet"]
    if output_dir is None:
        output_dir = settings.data_dir / "exports"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    console.print(f"[bold blue]Exporting reports for {year}[/bold blue]\n")

    exported: dict[str, list[Path]] = {}

    # Vendor intelligence
    console.print("  Exporting vendor intelligence...")
    vi = vendor_intelligence(settings, year)
    if not vi.is_empty():
        exported["vendor_intelligence"] = _export_df(
            vi, output_dir / f"vendor_intelligence_{year}", formats
        )

    # Balance trajectory
    console.print("  Exporting balance trajectory...")
    bt = balance_trajectory(settings, year)
    if not bt.is_empty():
        exported["balance_trajectory"] = _export_df(
            bt, output_dir / f"balance_trajectory_{year}", formats
        )

    # Top vendors
    console.print("  Exporting top vendors...")
    tv = vendor_spending(settings, year)
    if not tv.is_empty():
        exported["top_vendors"] = _export_df(
            tv, output_dir / f"top_vendors_{year}", formats
        )

    console.print(f"\n[bold green]✓ Reports exported to {output_dir}[/bold green]")
    return exported


def scheduled_pipeline(
    settings: Settings,
    mode: str = "incremental",
    export: bool = True,
) -> dict:
    """
    Complete pipeline for scheduled execution.

    Combines sync + analytics + export in one call.
    Suitable for cron/Task Scheduler.

    Args:
        settings: Configuration
        mode: "incremental" or "full" (default: incremental)
        export: Export reports after sync (default: True)

    Returns:
        Dict with sync results and export paths
    """
    timestamp = datetime.now().isoformat()
    console.print(f"[bold]Pipeline run: {timestamp}[/bold]\n")

    results = {"timestamp": timestamp, "mode": mode}

    # Sync
    if mode == "incremental":
        results["sync"] = incremental_update(settings)
    elif mode == "full":
        results["sync"] = full_refresh(settings)
    else:
        raise ValueError(f"Invalid mode: {mode}. Use 'incremental' or 'full'.")

    # Export
    if export:
        results["exports"] = export_reports(settings)

    return results


# ── Helper Functions ──


def _rebuild_analytics_for_year(settings: Settings, year: int) -> None:
    """Rebuild silver transactions and gold analytics for a given year."""
    # Check if bronze data exists
    if not bronze_exists(settings, f"transactions_{year}"):
        console.print(f"  [yellow]Skipping {year}: no bronze data[/yellow]")
        return

    # Silver: transactions
    console.print(f"  Building silver transactions for {year}...")
    silver_tx = build_silver_transactions(settings, year)
    if not silver_tx.is_empty():
        save_parquet(settings, "silver", f"transactions_{year}", silver_tx)

    # Gold: vendor intelligence (uses invoices, not year-specific)
    console.print(f"  Building vendor intelligence for {year}...")
    vendor_intelligence(settings, year)

    # Gold: balance trajectory
    console.print(f"  Building balance trajectory for {year}...")
    balance_trajectory(settings, year)


def _export_df(df: pl.DataFrame, base_path: Path, formats: list[str]) -> list[Path]:
    """Export a DataFrame to multiple formats."""
    paths = []
    for fmt in formats:
        if fmt == "csv":
            path = base_path.with_suffix(".csv")
            df.write_csv(path)
            paths.append(path)
        elif fmt == "parquet":
            path = base_path.with_suffix(".parquet")
            df.write_parquet(path)
            paths.append(path)
        else:
            console.print(f"  [yellow]Unknown format: {fmt}[/yellow]")
    return paths
