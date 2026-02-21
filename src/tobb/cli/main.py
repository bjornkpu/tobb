"""Tobb CLI — main entry point."""

from datetime import UTC, date
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from tobb import __version__

app = typer.Typer(
    name="tobb",
    help="CLI for condominium board management — finances, residents, and reporting.",
    no_args_is_help=True,
)
auth_app = typer.Typer(help="Authentication commands.")
sync_app = typer.Typer(help="Fetch and store data from TOBB API.")
finance_app = typer.Typer(help="Financial analysis and reporting.")
pipeline_app = typer.Typer(help="Data pipeline orchestration for scheduled workflows.")

app.add_typer(auth_app, name="auth")
app.add_typer(sync_app, name="sync")
app.add_typer(finance_app, name="finance")
app.add_typer(pipeline_app, name="pipeline")

console = Console()


def _settings():
    from tobb.config import load_settings

    return load_settings()


# ── Auth ──


@auth_app.command("login")
def auth_login(
    headless: Annotated[bool, typer.Option(help="Run browser in headless mode")] = True,
    visible: Annotated[
        bool, typer.Option("--visible", help="Show browser window")
    ] = False,
) -> None:
    """Log in to TOBB portal via browser and store JWT token."""
    from tobb.api.auth import login
    from tobb.config import save_credentials, save_token

    settings = _settings()

    email = settings.email
    password = settings.password.get_secret_value() if settings.password else None

    if not email:
        email = typer.prompt("Email")
    if not password:
        password = typer.prompt("Password", hide_input=True)

    console.print("[bold]Opening browser for TOBB login...[/bold]")
    try:
        token = login(email, password, headless=headless and not visible)
        save_token(settings, token)
        save_credentials(settings, email, password)
        console.print("[bold green]Login successful — token saved.[/bold green]")
    except Exception as e:
        console.print(f"[bold red]Login failed: {e}[/bold red]")
        raise typer.Exit(1) from None


@auth_app.command("status")
def auth_status() -> None:
    """Show current authentication status and token expiry."""
    from datetime import datetime

    from tobb.config import token_expiry

    settings = _settings()
    if settings.jwt_token:
        issued, expires = token_expiry(settings.jwt_token.get_secret_value())
        console.print("[green]Authenticated[/green] — JWT token is valid.")
        if issued:
            console.print(f"  Issued at:  {issued.strftime('%Y-%m-%d %H:%M UTC')}")
        if expires:
            remaining = expires - datetime.now(UTC)
            hours = int(remaining.total_seconds() // 3600)
            minutes = int((remaining.total_seconds() % 3600) // 60)
            console.print(
                f"  Expires at: {expires.strftime('%Y-%m-%d %H:%M UTC')} ({hours}h {minutes}m remaining)"
            )
        console.print(f"  Config dir: {settings.config_dir}")
    else:
        console.print("[yellow]Not authenticated[/yellow] — run `tobb auth login`.")
        console.print("  Token may be missing or expired.")


# ── Sync ──


@sync_app.command("all")
def sync_all(
    years: Annotated[
        list[int] | None,
        typer.Argument(
            help="Years to fetch transactions for (default: current + previous)"
        ),
    ] = None,
) -> None:
    """Fetch units and transactions from TOBB API."""
    import httpx

    from tobb.services.sync import sync_all as do_sync

    settings = _settings()
    if years is None:
        current_year = date.today().year
        years = [current_year - 1, current_year]
    try:
        do_sync(settings, years)
    except httpx.ConnectError:
        console.print(
            "[bold red]Connection failed[/bold red] — check your network/VPN and try again."
        )
        raise typer.Exit(1) from None
    except httpx.HTTPStatusError as e:
        console.print(
            f"[bold red]API error {e.response.status_code}[/bold red] — {e.response.text[:200]}"
        )
        raise typer.Exit(1) from None


@sync_app.command("units")
def sync_units() -> None:
    """Fetch units only."""
    import httpx

    from tobb.services.sync import sync_units as do_sync_units

    try:
        do_sync_units(_settings())
    except httpx.ConnectError:
        console.print(
            "[bold red]Connection failed[/bold red] — check your network/VPN and try again."
        )
        raise typer.Exit(1) from None
    except httpx.HTTPStatusError as e:
        console.print(
            f"[bold red]API error {e.response.status_code}[/bold red] — {e.response.text[:200]}"
        )
        raise typer.Exit(1) from None


@sync_app.command("transactions")
def sync_transactions(
    year: Annotated[int, typer.Argument(help="Year to fetch")] = 0,
) -> None:
    """Fetch transactions for a specific year."""
    import httpx

    from tobb.services.sync import sync_transactions as do_sync_tx

    if year == 0:
        year = date.today().year
    try:
        do_sync_tx(_settings(), year)
    except httpx.ConnectError:
        console.print(
            "[bold red]Connection failed[/bold red] — check your network/VPN and try again."
        )
        raise typer.Exit(1) from None
    except httpx.HTTPStatusError as e:
        console.print(
            f"[bold red]API error {e.response.status_code}[/bold red] — {e.response.text[:200]}"
        )
        raise typer.Exit(1) from None


@sync_app.command("invoices")
def sync_invoices_cmd() -> None:
    """Fetch all invoices with supplier details."""
    import httpx

    from tobb.services.sync import sync_invoices

    try:
        sync_invoices(_settings())
    except httpx.ConnectError:
        console.print(
            "[bold red]Connection failed[/bold red] — check your network/VPN and try again."
        )
        raise typer.Exit(1) from None
    except httpx.HTTPStatusError as e:
        console.print(
            f"[bold red]API error {e.response.status_code}[/bold red] — {e.response.text[:200]}"
        )
        raise typer.Exit(1) from None


# ── Finance ──


@finance_app.command("vendors")
def finance_vendors(
    year: Annotated[int, typer.Argument(help="Year to analyze")] = 0,
    top: Annotated[int, typer.Option(help="Number of top vendors to show")] = 15,
) -> None:
    """Show vendor spending breakdown."""
    from tobb.services.finance import vendor_spending

    if year == 0:
        year = date.today().year
    settings = _settings()
    df = vendor_spending(settings, year)

    if df.is_empty():
        console.print(f"[yellow]No expense data for {year}.[/yellow]")
        raise typer.Exit()

    table = Table(title=f"Leverandører {year}")
    table.add_column("Leverandør", style="bold")
    table.add_column("Ant.", justify="right")
    table.add_column("Total (NOK)", justify="right", style="red")

    for row in df.head(top).iter_rows(named=True):
        table.add_row(
            row["supplier"] or "(ukjent)",
            str(row["tx_count"]),
            f"{abs(row['total']):,.0f}".replace(",", " "),
        )
    console.print(table)


@finance_app.command("vendor-intel")
def finance_vendor_intelligence(
    year: Annotated[
        int | None, typer.Option(help="Year to analyze (default: all years)")
    ] = None,
    top: Annotated[int, typer.Option(help="Number of vendors to show")] = 20,
) -> None:
    """Vendor intelligence: services, contracts, contact info for cost-cutting decisions."""
    from tobb.services.finance import vendor_intelligence

    settings = _settings()
    df = vendor_intelligence(settings, year)

    if df.is_empty():
        console.print(
            "[yellow]No invoice data found. Run `tobb sync invoices` first.[/yellow]"
        )
        raise typer.Exit()

    year_label = f"{year}" if year else "All years"
    console.print(
        f"\n[bold cyan]Vendor Intelligence Report - {year_label}[/bold cyan]\n"
    )

    for row in df.head(top).iter_rows(named=True):
        supplier = row["supplier_name"] or "(ukjent)"
        total = abs(row["total_spent"])
        invoice_count = row["invoice_count"]
        contract_type = row["contract_type"]
        services = row["services"] or "No description"
        org_no = row["org_no"] or "N/A"
        contact = f"{row['email'] or ''} {row['phone'] or ''}".strip() or "No contact"

        # Truncate services if too long
        if len(services) > 120:
            services = services[:117] + "..."

        console.print(f"[bold white]{supplier}[/bold white]")
        console.print(f"  Org nr: {org_no}  |  Contact: {contact}")
        console.print(
            f"  Type: [yellow]{contract_type}[/yellow]  |  Invoices: {invoice_count}  |  Total: [red]{total:,.0f}[/red] NOK"
        )
        console.print(f"  Services: [dim]{services}[/dim]")
        console.print()


@finance_app.command("monthly")
def finance_monthly(
    year: Annotated[int, typer.Argument(help="Year to analyze")] = 0,
) -> None:
    """Show monthly spending trend."""
    from tobb.services.finance import monthly_spending

    if year == 0:
        year = date.today().year
    settings = _settings()
    df = monthly_spending(settings, year)

    if df.is_empty():
        console.print(f"[yellow]No expense data for {year}.[/yellow]")
        raise typer.Exit()

    month_names = [
        "",
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "Mai",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Okt",
        "Nov",
        "Des",
    ]

    table = Table(title=f"Månedlige utgifter {year}")
    table.add_column("Måned")
    table.add_column("Ant.", justify="right")
    table.add_column("Total (NOK)", justify="right", style="red")

    for row in df.iter_rows(named=True):
        m = row["month"]
        name = month_names[m] if 1 <= m <= 12 else str(m)
        table.add_row(
            name,
            str(row["tx_count"]),
            f"{abs(row['total']):,.0f}".replace(",", " "),
        )

    total = df["total"].sum()
    table.add_section()
    table.add_row(
        "[bold]Sum[/bold]", "", f"[bold]{abs(total):,.0f}[/bold]".replace(",", " ")
    )
    console.print(table)


@finance_app.command("recurring")
def finance_recurring(
    year: Annotated[int, typer.Argument(help="Year to analyze")] = 0,
    min_months: Annotated[int, typer.Option(help="Minimum months to qualify")] = 3,
) -> None:
    """Show recurring (fixed) costs — vendors active in 3+ months."""
    from tobb.services.finance import recurring_vendors

    if year == 0:
        year = date.today().year
    settings = _settings()
    df = recurring_vendors(settings, year, min_months=min_months)

    if df.is_empty():
        console.print(f"[yellow]No recurring vendors found for {year}.[/yellow]")
        raise typer.Exit()

    table = Table(title=f"Gjentakende kostnader {year} (≥{min_months} mnd)")
    table.add_column("Leverandør", style="bold")
    table.add_column("Måneder", justify="right")
    table.add_column("Ant.", justify="right")
    table.add_column("Total (NOK)", justify="right", style="red")

    for row in df.iter_rows(named=True):
        table.add_row(
            row["supplier"] or "(ukjent)",
            str(row["months_active"]),
            str(row["tx_count"]),
            f"{abs(row['total']):,.0f}".replace(",", " "),
        )
    console.print(table)


@finance_app.command("report")
def finance_report(
    year: Annotated[int, typer.Argument(help="Year to generate report for")] = 0,
    prev_year: Annotated[
        int | None, typer.Option("--prev", help="Previous year for comparison")
    ] = None,
    output: Annotated[Path | None, typer.Option("-o", help="Output file path")] = None,
) -> None:
    """Generate a full Norwegian financial report (markdown)."""
    from tobb.reports.markdown import generate_finance_report
    from tobb.services.finance import (
        budget_projection,
        monthly_spending,
        recurring_vendors,
        vendor_spending,
        year_over_year,
    )

    if year == 0:
        year = date.today().year
    if output is None:
        output = Path(f"rapport_{year}.md")

    settings = _settings()

    console.print(f"[bold]Generating financial report for {year}...[/bold]")

    vendors = vendor_spending(settings, year)
    monthly = monthly_spending(settings, year)
    recurring = recurring_vendors(settings, year)

    yoy = None
    if prev_year:
        yoy = year_over_year(settings, year, prev_year)

    projection = budget_projection(settings, year)

    report = generate_finance_report(
        year=year,
        vendor_df=vendors,
        monthly_df=monthly,
        recurring_df=recurring,
        yoy_df=yoy,
        projection_df=projection,
        output_path=output,
    )

    console.print(f"\n[bold green]Report saved to {output}[/bold green]")
    console.print(f"  {len(report)} characters, {report.count(chr(10))} lines")


@finance_app.command("import-csv")
def finance_import_csv(
    path: Annotated[Path, typer.Argument(help="Path to fakturaer.csv")],
) -> None:
    """Import a Norwegian invoice CSV file into the bronze layer."""
    from tobb.storage.local import import_invoices_csv, save_bronze_json

    if not path.exists():
        console.print(f"[red]File not found: {path}[/red]")
        raise typer.Exit(1)

    settings = _settings()
    df = import_invoices_csv(path)
    save_bronze_json(settings, "invoices", df.to_dicts())
    console.print(f"[green]Imported {len(df)} invoices from {path}[/green]")


# ── Pipeline ──


@pipeline_app.command("update")
def pipeline_update(
    year: Annotated[
        int | None, typer.Option(help="Year to sync (default: current year)")
    ] = None,
    month: Annotated[
        int | None, typer.Option(help="Month to sync (default: current month)")
    ] = None,
    no_analytics: Annotated[
        bool, typer.Option("--no-analytics", help="Skip rebuilding analytics")
    ] = False,
) -> None:
    """Incremental update: sync current month + rebuild analytics."""
    import httpx

    from tobb.services.pipelines import incremental_update

    if year is None:
        year = date.today().year
    if month is None:
        month = date.today().month

    settings = _settings()
    try:
        result = incremental_update(
            settings,
            current_year=year,
            current_month=month,
            rebuild_analytics=not no_analytics,
        )
        console.print(
            f"\n[bold green]✓ Updated:[/bold green] {result['units']} units, "
            f"{result['transactions']} transactions, {result['invoices']} invoices"
        )
    except httpx.ConnectError:
        console.print(
            "[bold red]Connection failed[/bold red] — check your network/VPN."
        )
        raise typer.Exit(1) from None
    except Exception as e:
        console.print(f"[bold red]Pipeline failed:[/bold red] {e}")
        raise typer.Exit(1) from None


@pipeline_app.command("refresh")
def pipeline_refresh(
    start_year: Annotated[int, typer.Option(help="First year to sync")] = 2016,
    end_year: Annotated[
        int | None, typer.Option(help="Last year to sync (default: current year)")
    ] = None,
) -> None:
    """Full refresh: sync all data from scratch."""
    import httpx

    from tobb.services.pipelines import full_refresh

    if end_year is None:
        end_year = date.today().year

    settings = _settings()
    try:
        result = full_refresh(settings, start_year=start_year, end_year=end_year)
        console.print(
            f"\n[bold green]✓ Refreshed:[/bold green] {result['units']} units, "
            f"{result['transactions']} transactions, {result['invoices']} invoices"
        )
    except httpx.ConnectError:
        console.print(
            "[bold red]Connection failed[/bold red] — check your network/VPN."
        )
        raise typer.Exit(1) from None
    except Exception as e:
        console.print(f"[bold red]Pipeline failed:[/bold red] {e}")
        raise typer.Exit(1) from None


@pipeline_app.command("export")
def pipeline_export(
    year: Annotated[
        int | None, typer.Option(help="Year to export (default: current year)")
    ] = None,
    output_dir: Annotated[
        Path | None, typer.Option(help="Export directory (default: data/exports)")
    ] = None,
    formats: Annotated[
        str, typer.Option(help="Export formats (comma-separated: csv,parquet)")
    ] = "csv,parquet",
) -> None:
    """Export analytics to BI-friendly formats (CSV, Parquet)."""
    from tobb.services.pipelines import export_reports

    if year is None:
        year = date.today().year

    settings = _settings()
    format_list = [f.strip() for f in formats.split(",")]

    try:
        result = export_reports(
            settings, year=year, output_dir=output_dir, formats=format_list
        )
        total_files = sum(len(paths) for paths in result.values())
        console.print(f"\n[bold green]✓ Exported {total_files} files[/bold green]")
        for report_name, paths in result.items():
            for path in paths:
                console.print(f"  {path.name}")
    except Exception as e:
        console.print(f"[bold red]Export failed:[/bold red] {e}")
        raise typer.Exit(1) from None


@pipeline_app.command("run")
def pipeline_run(
    mode: Annotated[
        str, typer.Option(help="Pipeline mode: incremental or full")
    ] = "incremental",
    export: Annotated[
        bool, typer.Option("--export/--no-export", help="Export reports after sync")
    ] = True,
) -> None:
    """Complete pipeline: sync + rebuild + export.

    Use this for scheduled jobs (cron, Task Scheduler).
    """
    import httpx

    from tobb.services.pipelines import scheduled_pipeline

    settings = _settings()
    try:
        result = scheduled_pipeline(settings, mode=mode, export=export)
        console.print(f"\n[bold green]✓ Pipeline complete ({mode} mode)[/bold green]")
        if "sync" in result:
            sync = result["sync"]
            console.print(
                f"  Synced: {sync.get('units', 0)} units, "
                f"{sync.get('transactions', 0)} transactions, "
                f"{sync.get('invoices', 0)} invoices"
            )
        if result.get("exports"):
            total = sum(len(p) for p in result["exports"].values())
            console.print(f"  Exported: {total} files")
    except httpx.ConnectError:
        console.print(
            "[bold red]Connection failed[/bold red] — check your network/VPN."
        )
        raise typer.Exit(1) from None
    except Exception as e:
        console.print(f"[bold red]Pipeline failed:[/bold red] {e}")
        raise typer.Exit(1) from None


# ── Top-level ──


@app.command("init")
def init(
    data_dir: Annotated[
        str | None, typer.Option("--data-dir", help="Data directory (supports ~)")
    ] = None,
) -> None:
    """Set up config and data directories for first use."""
    import json

    from tobb.config import _default_config_dir

    config_dir = _default_config_dir()
    config_dir.mkdir(parents=True, exist_ok=True)

    # config.json
    config_file = config_dir / "config.json"
    existing_cfg: dict = {}
    if config_file.exists():
        existing_cfg = json.loads(config_file.read_text(encoding="utf-8"))
        console.print("  [dim]Existing config.json found[/dim]")

    if data_dir:
        existing_cfg["data_dir"] = data_dir
    elif "data_dir" not in existing_cfg:
        default = "~/tobb-data"
        answer = typer.prompt("Data directory", default=default)
        existing_cfg["data_dir"] = answer

    config_file.write_text(json.dumps(existing_cfg, indent=2), encoding="utf-8")
    console.print(f"  [green]Wrote[/green] {config_file}")

    # secrets.json (create empty if missing)
    secrets_file = config_dir / "secrets.json"
    if not secrets_file.exists():
        secrets_file.write_text("{}\n", encoding="utf-8")
        console.print(f"  [green]Created[/green] {secrets_file}")
    else:
        console.print("  [dim]secrets.json already exists[/dim]")

    # Resolve and create data dir
    resolved_data = Path(existing_cfg["data_dir"]).expanduser()
    resolved_data.mkdir(parents=True, exist_ok=True)
    for subdir in ("bronze", "silver", "gold"):
        (resolved_data / subdir).mkdir(exist_ok=True)
    console.print(
        f"  [green]Created[/green] {resolved_data}/ (bronze/, silver/, gold/)"
    )

    console.print()
    console.print("[bold green]Setup complete.[/bold green] Next steps:")
    console.print("  1. tobb auth login")
    console.print("  2. tobb sync all")
    console.print("  3. tobb finance report 2025")


@app.command("version")
def version() -> None:
    """Show version information."""
    console.print(f"tobb v{__version__}")


@app.command("config")
def show_config() -> None:
    """Show current configuration paths."""
    settings = _settings()
    console.print(f"Config dir:  {settings.config_dir}")
    console.print(f"Data dir:    {settings.data_dir}")
    console.print(f"API base:    {settings.api_base_url}")
    console.print(f"Client ID:   {settings.client_id}")
