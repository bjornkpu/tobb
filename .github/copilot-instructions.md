# Copilot/AI Agent Instructions for the `tobb` Codebase

## Project Overview
- **Purpose:** Modern CLI for condominium board management — financial analysis, resident data, and reporting for Norwegian "borettslag" boards.
- **Stack:** Python 3.14+, Typer CLI, Polars, Pydantic, Playwright, Rich, HTTPX. Uses medallion data pattern (bronze/silver/gold).
- **Entry point:** `tobb` CLI (see `src/tobb/cli/main.py`).

## Architecture & Data Flow
- **CLI Layer:** Thin Typer commands in `src/tobb/cli/main.py` delegate to services.
- **Services:** Business logic in `src/tobb/services/` (e.g., `finance.py` for analysis, `sync.py` for data sync).
- **API Clients:** External API calls in `src/tobb/api/` (TOBB, Brreg, Auth).
- **Storage:** Local file-based, medallion pattern:
  - **Bronze:** Raw JSON in `data/bronze/` (from API or CSV import)
  - **Silver:** Cleaned/normalized Parquet in `data/silver/` (Polars)
  - **Gold:** (future) for reporting/aggregation
- **Config:**
  - Non-secrets: `~/.config/tobb/config.json` (supports `~` expansion)
  - Secrets: `~/.config/tobb/secrets.json` (JWT, credentials)
  - Data dir is configurable via config file or `TOBB_DATA_DIR` env var

## Key Patterns & Conventions
- **Data pipeline:** Always bronze → silver. Never mutate bronze. Silver is rebuilt from bronze if missing/stale.
- **Supplier extraction:** If `supplierName` is null, extract supplier from `text` field using regex/patterns (see `build_silver_transactions`).
- **Auth:**
  - Uses Playwright to automate browser login and intercept the real access token (not just id_token_hint cookie).
  - Token expiry is read from JWT `exp` claim, not hardcoded.
- **CLI commands:**
  - `tobb init` — interactive setup (creates config, secrets, data dirs)
  - `tobb auth login` — headless by default, use `--visible` to show browser
  - `tobb sync all|units|transactions` — fetches and stores data
  - `tobb finance ...` — analysis/reporting
- **Testing:**
  - Use `uv run pytest` for tests, `uv run ruff check` for lint
  - Test data is minimal and lives in `tests/`
- **Global install:** `uv tool install -e .` for global CLI, but devs should prefer `uv run tobb ...` for local changes

## Integration & External APIs
- **TOBB API:**
  - Base: `https://api.bbld.io` (units: `/hu/client/{client_id}/units`, transactions: `/KeyFigures/querytransactions`)
  - Requires valid access token (see Auth above)
- **Brreg API:** Used for vendor enrichment (see `api/brreg.py`)
- **Playwright:** Used for browser automation in login flow

## Project-Specific Tips
- **Never write to silver/gold directly — always rebuild from bronze.**
- **If you see all vendors as (ukjent),** check supplier extraction logic and bronze data.
- **Data dir can be overridden in config or via env.**
- **All config/secrets are per-user, not per-project.**
- **For new years, just sync transactions and run analysis — no code changes needed.**

## Key Files
- `src/tobb/cli/main.py` — CLI entry, command wiring
- `src/tobb/services/finance.py` — financial analysis, supplier extraction
- `src/tobb/services/sync.py` — data sync orchestration
- `src/tobb/api/auth.py` — Playwright login, token capture
- `src/tobb/storage/local.py` — medallion storage helpers
- `README.md` — quickstart, dev workflow, file locations

---

If unsure about a workflow or pattern, check the README and the corresponding service or storage file. When in doubt, prefer explicit, readable code over cleverness.
