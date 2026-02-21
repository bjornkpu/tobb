"""Data sync service — fetch from TOBB API and store locally."""

from rich.console import Console

from tobb.api.tobb import fetch_all_invoices, fetch_all_units, fetch_transactions
from tobb.config import Settings
from tobb.storage.local import save_bronze_json

console = Console()


def sync_units(settings: Settings) -> int:
    console.print("[bold]Fetching units from TOBB API...[/bold]")
    units = fetch_all_units(settings)
    save_bronze_json(settings, "units", units)
    console.print(f"  Saved {len(units)} units to bronze layer")
    return len(units)


def sync_transactions(
    settings: Settings, year: int, months: range | None = None
) -> int:
    if months is None:
        months = range(1, 13)

    all_transactions: list[dict] = []
    for month in months:
        console.print(f"  Fetching transactions for {year}-{month:02d}...")
        try:
            page = fetch_transactions(settings, year, month)
            for t in page.transactions:
                all_transactions.append(t.model_dump())
        except Exception as e:
            console.print(f"  [yellow]Skipped {year}-{month:02d}: {e}[/yellow]")

    save_bronze_json(settings, f"transactions_{year}", all_transactions)
    console.print(f"  Saved {len(all_transactions)} transactions for {year}")
    return len(all_transactions)


def sync_invoices(settings: Settings, scope: str = "All") -> int:
    """Fetch all invoices with supplier and description details."""
    console.print("[bold]Fetching invoices from TOBB API...[/bold]")
    invoices = fetch_all_invoices(settings, scope=scope)
    save_bronze_json(settings, "invoices", invoices)
    console.print(f"  Saved {len(invoices)} invoices to bronze layer")
    return len(invoices)


def sync_all(settings: Settings, years: list[int]) -> None:
    console.print("[bold blue]Starting data sync...[/bold blue]\n")
    sync_units(settings)
    console.print()
    for year in years:
        sync_transactions(settings, year)
    console.print("\n[bold green]Sync complete.[/bold green]")
