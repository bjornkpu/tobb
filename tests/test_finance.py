"""Tests for financial analysis service."""

import json
from pathlib import Path

import polars as pl
import pytest

from tobb.config import Settings
from tobb.services.finance import (
    monthly_spending,
    recurring_vendors,
    vendor_spending,
)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        config_dir=tmp_path / "config",
        jwt_token=None,
    )


def _write_bronze_transactions(settings: Settings, year: int, txns: list[dict]) -> None:
    bronze = settings.data_dir / "bronze"
    bronze.mkdir(parents=True, exist_ok=True)
    (bronze / f"transactions_{year}.json").write_text(
        json.dumps(txns), encoding="utf-8"
    )


class TestVendorSpending:
    def test_should_group_by_supplier_when_transactions_exist(
        self, settings: Settings
    ) -> None:
        # Arrange
        txns = [
            {"id": 1, "date": "2025-01-15T00:00:00", "text": "Inv 1", "balance": -5000.0, "supplierName": "  Vendor A  ", "period": 202501},
            {"id": 2, "date": "2025-02-10T00:00:00", "text": "Inv 2", "balance": -3000.0, "supplierName": "Vendor A", "period": 202502},
            {"id": 3, "date": "2025-03-05T00:00:00", "text": "Inv 3", "balance": -2000.0, "supplierName": "Vendor B", "period": 202503},
            {"id": 4, "date": "2025-04-01T00:00:00", "text": "Inc 1", "balance": 10000.0, "supplierName": "Fellesutg", "period": 202504},
        ]
        _write_bronze_transactions(settings, 2025, txns)

        # Act
        df = vendor_spending(settings, 2025)

        # Assert
        assert not df.is_empty()
        # Only expenses (negative balance)
        vendors = df["supplier"].to_list()
        assert "Fellesutg" not in vendors


class TestRecurringVendors:
    def test_should_find_vendors_active_in_multiple_months(
        self, settings: Settings
    ) -> None:
        # Arrange — Vendor A appears in 3 months, Vendor B in 1
        txns = [
            {"id": 1, "date": "2025-01-15T00:00:00", "text": "x", "balance": -1000.0, "supplierName": "Vendor A", "period": 202501},
            {"id": 2, "date": "2025-02-15T00:00:00", "text": "x", "balance": -1000.0, "supplierName": "Vendor A", "period": 202502},
            {"id": 3, "date": "2025-03-15T00:00:00", "text": "x", "balance": -1000.0, "supplierName": "Vendor A", "period": 202503},
            {"id": 4, "date": "2025-01-20T00:00:00", "text": "x", "balance": -500.0, "supplierName": "Vendor B", "period": 202501},
        ]
        _write_bronze_transactions(settings, 2025, txns)

        # Act
        df = recurring_vendors(settings, 2025, min_months=3)

        # Assert
        assert len(df) == 1
        assert df["supplier"][0] == "Vendor A"
        assert df["months_active"][0] == 3


class TestMonthlySpending:
    def test_should_aggregate_by_month_when_expenses_exist(
        self, settings: Settings
    ) -> None:
        # Arrange
        txns = [
            {"id": 1, "date": "2025-01-10T00:00:00", "text": "x", "balance": -1000.0, "supplierName": "A", "period": 202501},
            {"id": 2, "date": "2025-01-20T00:00:00", "text": "x", "balance": -2000.0, "supplierName": "B", "period": 202501},
            {"id": 3, "date": "2025-02-10T00:00:00", "text": "x", "balance": -500.0, "supplierName": "A", "period": 202502},
        ]
        _write_bronze_transactions(settings, 2025, txns)

        # Act
        df = monthly_spending(settings, 2025)

        # Assert
        assert len(df) == 2
        jan = df.filter(pl.col("month") == 1)
        assert jan["tx_count"][0] == 2
        assert jan["total"][0] == pytest.approx(-3000.0)
