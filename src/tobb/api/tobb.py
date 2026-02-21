"""TOBB Portal API client — units, transactions, invoices."""

from typing import Any

import httpx

from tobb.config import Settings
from tobb.models.generated import (
    BudgetsResponse,
    ClientLoansResponse,
    InvoicesResponse,
    TransactionsPageResponse,
    UnitOwnersResponse,
    UnitResidentsResponse,
    UnitsPageResponse,
)


def _headers(settings: Settings) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "x-api-version": "2.0",
        "Ocp-Apim-Subscription-Key": settings.ocp_apim_subscription_key,
        "APIM-BBLCode": "tobb",
        "Origin": "https://tobb.bbl.no",
        "Referer": "https://tobb.bbl.no/",
        "User-Agent": "tobb-cli/1.0",
        "From": "https://github.com/bjornkpu/tobb",
    }
    if settings.jwt_token:
        headers["Authorization"] = f"Bearer {settings.jwt_token.get_secret_value()}"
    return headers


def _keyfigures_headers(settings: Settings) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "x-api-version": "1.0",
        "Ocp-Apim-Subscription-Key": settings.ocp_apim_subscription_key,
        "APIM-BBLCode": "tobb",
        "Referer": "https://tobb.bbl.no/",
    }
    if settings.jwt_token:
        headers["Authorization"] = f"Bearer {settings.jwt_token.get_secret_value()}"
    return headers


def _require_token(settings: Settings) -> None:
    if not settings.jwt_token:
        raise ValueError("No JWT token configured. Run `tobb auth login` first.")


def fetch_units(
    settings: Settings,
    *,
    take: int = 100,
    skip: int = 0,
) -> UnitsPageResponse:
    _require_token(settings)
    with httpx.Client(timeout=settings.api_timeout) as client:
        resp = client.post(
            f"{settings.api_base_url}/hu/client/{settings.client_id}/units",
            headers=_headers(settings),
            json={
                "searchText": None,
                "sortcolumn": "ShareOrSectionNumber",
                "sortorder": "Ascending",
                "take": take,
                "skip": skip,
                "clientId": settings.client_id,
            },
        )
        resp.raise_for_status()
        return UnitsPageResponse.model_validate(resp.json())


def fetch_all_units(settings: Settings) -> list[dict[str, Any]]:
    """Paginate through all units and return raw dicts."""
    _require_token(settings)
    all_units: list[dict[str, Any]] = []
    skip = 0
    take = 100
    while True:
        page = fetch_units(settings, take=take, skip=skip)
        all_units.extend([u.model_dump() for u in page.result])
        if not page.morePages:
            break
        skip += take
    return all_units


def fetch_transactions(
    settings: Settings, year: int, month: int
) -> TransactionsPageResponse:
    _require_token(settings)
    period = year * 100 + month
    with httpx.Client(timeout=settings.api_timeout) as client:
        resp = client.post(
            f"{settings.api_base_url}/KeyFigures/querytransactions",
            headers=_keyfigures_headers(settings),
            json={
                "clientId": settings.client_id,
                "accountNr": settings.account_nr,
                "year": year,
                "period": period,
                "searchText": "",
            },
        )
        resp.raise_for_status()
        return TransactionsPageResponse.model_validate(resp.json())


def fetch_budgets(settings: Settings) -> BudgetsResponse:
    """Fetch all budgets for the client."""
    _require_token(settings)
    with httpx.Client(timeout=settings.api_timeout) as client:
        resp = client.get(
            f"{settings.api_base_url}/budget/clients/{settings.client_id}/budgets/all",
            headers=_headers(settings),
        )
        resp.raise_for_status()
        return BudgetsResponse.model_validate(resp.json())


def fetch_client_loans(settings: Settings) -> ClientLoansResponse:
    """Fetch all loans for the client."""
    _require_token(settings)
    with httpx.Client(timeout=settings.api_timeout) as client:
        resp = client.get(
            f"{settings.api_base_url}/Loan/{settings.client_id}/loans",
            headers=_headers(settings),
        )
        resp.raise_for_status()
        return ClientLoansResponse.model_validate(resp.json())


def fetch_unit_owners(settings: Settings, unit_id: str) -> UnitOwnersResponse:
    """Fetch owners for a specific unit."""
    _require_token(settings)
    with httpx.Client(timeout=settings.api_timeout) as client:
        resp = client.get(
            f"{settings.api_base_url}/hu/unit/{unit_id}/owners",
            headers=_headers(settings),
        )
        resp.raise_for_status()
        return UnitOwnersResponse.model_validate(resp.json())


def fetch_unit_residents(settings: Settings, unit_id: str) -> UnitResidentsResponse:
    """Fetch residents for a specific unit."""
    _require_token(settings)
    with httpx.Client(timeout=settings.api_timeout) as client:
        resp = client.get(
            f"{settings.api_base_url}/hu/unit/{unit_id}/residents",
            headers=_headers(settings),
        )
        resp.raise_for_status()
        return UnitResidentsResponse.model_validate(resp.json())


def fetch_invoices(
    settings: Settings,
    *,
    take: int = 100,
    skip: int = 0,
    search_text: str = "",
    scope: str = "All",
) -> InvoicesResponse:
    """Fetch invoices with full supplier and description details."""
    _require_token(settings)
    with httpx.Client(timeout=settings.api_timeout) as client:
        resp = client.post(
            f"{settings.api_base_url}/invoicearchive/invoices",
            headers=_keyfigures_headers(settings),  # Use v1.0 API like KeyFigures
            json={
                "searchText": search_text,
                "scope": scope,
                "sortColumn": "InvoiceDate",
                "sortorder": "Descending",
                "take": take,
                "skip": skip,
                "clientId": settings.client_id,
            },
        )
        resp.raise_for_status()
        return InvoicesResponse.model_validate(resp.json())


def fetch_all_invoices(settings: Settings, scope: str = "All") -> list[dict[str, Any]]:
    """Paginate through all invoices and return raw dicts."""
    _require_token(settings)
    all_invoices: list[dict[str, Any]] = []
    skip = 0
    take = 100
    while True:
        page = fetch_invoices(settings, take=take, skip=skip, scope=scope)
        if page.result:
            all_invoices.extend([item.model_dump() for item in page.result])
        if not page.morePages:
            break
        skip += take
    return all_invoices
