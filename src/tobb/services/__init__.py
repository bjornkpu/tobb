"""Service layer exports for programmatic access.

Import these functions directly for data engineering workflows:

    from tobb.services import incremental_update, vendor_intelligence
    from tobb.config import load_settings

    settings = load_settings()
    result = incremental_update(settings)
    vendors = vendor_intelligence(settings, year=2025)
"""

# Sync services
# Finance/analytics services
from tobb.services.finance import (
    balance_trajectory,
    build_silver_transactions,
    vendor_intelligence,
    vendor_spending,
)

# Pipeline orchestration
from tobb.services.pipelines import (
    export_reports,
    full_refresh,
    incremental_update,
    scheduled_pipeline,
)
from tobb.services.sync import (
    sync_all,
    sync_invoices,
    sync_transactions,
    sync_units,
)

__all__ = [
    # Sync
    "sync_all",
    "sync_invoices",
    "sync_transactions",
    "sync_units",
    # Analytics
    "balance_trajectory",
    "build_silver_transactions",
    "vendor_intelligence",
    "vendor_spending",
    # Pipelines
    "export_reports",
    "full_refresh",
    "incremental_update",
    "scheduled_pipeline",
]
