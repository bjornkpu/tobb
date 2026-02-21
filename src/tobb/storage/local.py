"""Local file-based storage — bronze (JSON) and silver/gold (Parquet)."""

import json
from pathlib import Path

import polars as pl

from tobb.config import Settings


def _bronze_dir(settings: Settings) -> Path:
    return settings.data_dir / "bronze"


def _silver_dir(settings: Settings) -> Path:
    return settings.data_dir / "silver"


def _gold_dir(settings: Settings) -> Path:
    return settings.data_dir / "gold"


# ── Bronze (raw JSON) ──


def save_bronze_json(settings: Settings, name: str, data: list | dict) -> Path:
    d = _bronze_dir(settings)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_bronze_json(settings: Settings, name: str) -> list | dict:
    path = _bronze_dir(settings) / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"Bronze file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def bronze_exists(settings: Settings, name: str) -> bool:
    return (_bronze_dir(settings) / f"{name}.json").exists()


# ── Silver / Gold (Parquet) ──


def save_parquet(settings: Settings, layer: str, name: str, df: pl.DataFrame) -> Path:
    if layer == "silver":
        d = _silver_dir(settings)
    elif layer == "gold":
        d = _gold_dir(settings)
    else:
        raise ValueError(f"Unknown layer: {layer}")
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{name}.parquet"
    df.write_parquet(path)
    return path


def load_parquet(settings: Settings, layer: str, name: str) -> pl.DataFrame:
    if layer == "silver":
        d = _silver_dir(settings)
    elif layer == "gold":
        d = _gold_dir(settings)
    else:
        raise ValueError(f"Unknown layer: {layer}")
    path = d / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{layer.title()} file not found: {path}")
    return pl.read_parquet(path)


def parquet_exists(settings: Settings, layer: str, name: str) -> bool:
    if layer == "silver":
        d = _silver_dir(settings)
    elif layer == "gold":
        d = _gold_dir(settings)
    else:
        return False
    return (d / f"{name}.parquet").exists()


# ── CSV import (for legacy fakturaer.csv files) ──


def import_invoices_csv(path: Path) -> pl.DataFrame:
    """Read a Norwegian-formatted invoice CSV and return cleaned DataFrame."""
    df = pl.read_csv(path, separator=";")

    if "Beløp" in df.columns:
        df = df.with_columns(
            pl.col("Beløp")
            .str.replace_all(r"[ \u00a0]", "")
            .str.replace(",", ".")
            .str.replace("\u2212", "-")
            .cast(pl.Float64)
            .alias("amount")
        )

    date_cols = ["Fakturadato", "Forfall"]
    for col in date_cols:
        if col in df.columns:
            df = df.with_columns(pl.col(col).str.to_date("%d.%m.%Y"))

    rename_map: dict[str, str] = {}
    if "Leverandør" in df.columns:
        rename_map["Leverandør"] = "vendor"
    if "Fakturadato" in df.columns:
        rename_map["Fakturadato"] = "invoice_date"
    if "Forfall" in df.columns:
        rename_map["Forfall"] = "due_date"

    if rename_map:
        df = df.rename(rename_map)

    keep = [c for c in ["vendor", "amount", "invoice_date", "due_date"] if c in df.columns]
    return df.select(keep)
