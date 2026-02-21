"""Tests for Norwegian format parsing and storage utilities."""

from pathlib import Path

import pytest

from tobb.storage.local import import_invoices_csv


class TestImportInvoicesCsv:
    def test_should_parse_norwegian_amounts_when_valid_csv(self, tmp_path: Path) -> None:
        # Arrange
        csv_content = "Leverandør;Beløp;Fakturadato;Forfall\n"
        csv_content += "Vendor A;1 234,56;01.03.2025;15.03.2025\n"
        csv_content += "Vendor B;\u22121 000,00;15.06.2025;30.06.2025\n"
        csv_file = tmp_path / "test.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        # Act
        df = import_invoices_csv(csv_file)

        # Assert
        assert len(df) == 2
        assert "vendor" in df.columns
        assert "amount" in df.columns
        assert df["vendor"][0] == "Vendor A"
        assert df["amount"][0] == pytest.approx(1234.56)
        assert df["amount"][1] == pytest.approx(-1000.0)
