"""Norwegian markdown report generation."""

from datetime import date
from pathlib import Path

import polars as pl


def _fmt_nok(value: float) -> str:
    """Format as NOK with space thousands separator."""
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def generate_finance_report(
    year: int,
    vendor_df: pl.DataFrame,
    monthly_df: pl.DataFrame,
    recurring_df: pl.DataFrame,
    yoy_df: pl.DataFrame | None = None,
    projection_df: pl.DataFrame | None = None,
    output_path: Path | None = None,
) -> str:
    sections: list[str] = []

    sections.append(f"# Økonomirapport {year}\n")
    sections.append(
        f"*Generert {date.today().strftime('%d.%m.%Y')} — "
        f"basert på transaksjonsdata fra Tobb.*\n"
    )

    # ── Key metrics ──
    if not vendor_df.is_empty():
        total_spent = vendor_df["total"].sum()
        n_vendors = len(vendor_df)
        top_vendor = vendor_df.row(0, named=True) if len(vendor_df) > 0 else None

        sections.append("## Nøkkeltall\n")
        sections.append(f"- **Totale utgifter**: {_fmt_nok(abs(total_spent))} NOK")
        sections.append(f"- **Antall leverandører**: {n_vendors}")
        if top_vendor:
            sections.append(
                f"- **Største leverandør**: {top_vendor['supplier']} "
                f"({_fmt_nok(abs(top_vendor['total']))} NOK)"
            )
        sections.append("")

    # ── Top vendors ──
    if not vendor_df.is_empty():
        sections.append("## Topp leverandører etter utgifter\n")
        sections.append("| Leverandør | Ant. trans. | Total (NOK) |")
        sections.append("|---|---:|---:|")
        for row in vendor_df.head(15).iter_rows(named=True):
            sections.append(
                f"| {row['supplier'] or '(ukjent)'} | {row['tx_count']} | {_fmt_nok(abs(row['total']))} |"
            )
        sections.append("")

    # ── Recurring costs ──
    if not recurring_df.is_empty():
        sections.append("## Faste/gjentakende kostnader\n")
        sections.append("*Leverandører med transaksjoner i 3 eller flere måneder.*\n")
        sections.append("| Leverandør | Måneder | Total (NOK) |")
        sections.append("|---|---:|---:|")
        for row in recurring_df.iter_rows(named=True):
            sections.append(
                f"| {row['supplier'] or '(ukjent)'} | {row['months_active']} | {_fmt_nok(abs(row['total']))} |"
            )
        sections.append("")

    # ── Monthly trend ──
    if not monthly_df.is_empty():
        sections.append("## Månedlig utgiftsutvikling\n")
        month_names = [
            "", "Jan", "Feb", "Mar", "Apr", "Mai", "Jun",
            "Jul", "Aug", "Sep", "Okt", "Nov", "Des",
        ]
        sections.append("| Måned | Ant. trans. | Total (NOK) |")
        sections.append("|---|---:|---:|")
        for row in monthly_df.iter_rows(named=True):
            m = row["month"]
            name = month_names[m] if 1 <= m <= 12 else str(m)
            sections.append(
                f"| {name} | {row['tx_count']} | {_fmt_nok(abs(row['total']))} |"
            )
        sections.append("")

    # ── Year-over-year ──
    if yoy_df is not None and not yoy_df.is_empty():
        sections.append("## Endring fra forrige år\n")
        sections.append("| Leverandør | I år (NOK) | Forrige (NOK) | Endring (NOK) |")
        sections.append("|---|---:|---:|---:|")
        for row in yoy_df.head(15).iter_rows(named=True):
            curr = abs(row.get("total") or 0)
            prev = abs(row.get("total_prev") or 0)
            delta = row.get("delta") or 0
            sections.append(
                f"| {row['supplier'] or '(ukjent)'} | {_fmt_nok(curr)} | {_fmt_nok(prev)} | {_fmt_nok(delta)} |"
            )
        sections.append("")

    # ── Budget projection ──
    if projection_df is not None and not projection_df.is_empty():
        proj_year = projection_df["projected_year"][0]
        sections.append(f"## Budsjettprognose {proj_year}\n")
        sections.append(
            "*Basert på forrige års månedlige utgifter (ren fremskrivning).*\n"
        )
        month_names = [
            "", "Jan", "Feb", "Mar", "Apr", "Mai", "Jun",
            "Jul", "Aug", "Sep", "Okt", "Nov", "Des",
        ]
        sections.append("| Måned | Prognose (NOK) |")
        sections.append("|---|---:|")
        for row in projection_df.iter_rows(named=True):
            m = row["month"]
            name = month_names[m] if 1 <= m <= 12 else str(m)
            sections.append(f"| {name} | {_fmt_nok(abs(row['projected_total']))} |")
        total_proj = projection_df["projected_total"].sum()
        sections.append(f"\n**Estimert årssum**: {_fmt_nok(abs(total_proj))} NOK\n")

    # ── Recommendations ──
    sections.append("## Anbefalinger\n")
    sections.append(
        "- Gjennomgå de største leverandørene — finnes det rimeligere alternativer?"
    )
    sections.append(
        "- Se på gjentakende kostnader — er alle abonnementer/avtaler fortsatt nødvendige?"
    )
    sections.append(
        "- Sammenlign med forrige år — forstå hva som driver økte kostnader."
    )
    sections.append(
        "- Vurder å innhente tilbud fra konkurrerende leverandører for de dyreste postene."
    )
    sections.append("")
    sections.append("---\n*Rapporten er generert automatisk av `tobb` CLI.*\n")

    report = "\n".join(sections)

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report, encoding="utf-8")

    return report
