# tobb

CLI for condominium board management — financial analysis, resident data, and reporting.

## Quick start

```bash
# Install dependencies (one-time)
uv sync --group dev

# Install browser for TOBB login (one-time)
uv run playwright install chromium

# Run any command via uv
uv run tobb --help
```

No global install needed — `uv run tobb` handles everything.

### Global install (optional)

```bash
# Install globally so `tobb` works from anywhere (editable — code changes apply immediately)
uv tool install -e .

# Now just use:
tobb --help

# To uninstall later:
uv tool uninstall tobb
```

## First-time setup

```bash
# 1. Log in to TOBB portal (opens browser)
uv run tobb auth login

# 2. Fetch financial data
uv run tobb sync all 2024 2025

# 3. Analyze
uv run tobb finance vendors 2025
uv run tobb finance recurring 2025
uv run tobb finance monthly 2025

# 4. Generate report for årsmøtet
uv run tobb finance report 2025 --prev 2024
```

## Commands

| Command | What it does |
|---|---|
| `tobb auth login` | Browser login → saves JWT to `~/.config/tobb/` |
| `tobb auth status` | Check if authenticated |
| `tobb sync all [YEARS]` | Fetch units + transactions |
| `tobb sync units` | Fetch units only |
| `tobb sync transactions YEAR` | Fetch transactions for a year |
| `tobb sync invoices` | Fetch all invoices with supplier details |
| `tobb finance vendors [YEAR]` | Vendor spending breakdown |
| `tobb finance vendor-intel [--year YEAR]` | Vendor intelligence: services, contracts, contacts |
| `tobb finance monthly [YEAR]` | Monthly spending trend |
| `tobb finance recurring [YEAR]` | Recurring costs (3+ months) |
| `tobb finance report [YEAR]` | Full Norwegian markdown report |
| `tobb finance import-csv PATH` | Import legacy fakturaer.csv |
| `tobb config` | Show config/data paths |

## Where things live

| What | Where |
|---|---|
| Credentials & secrets | `~/.config/tobb/secrets.json` |
| Downloaded data (bronze/silver/gold) | `data/` (gitignored) |
| Generated reports | Project root (`rapport_2025.md`) |

## Development

```bash
uv run pytest             # run tests
uv run ruff check src/    # lint
uv run ruff format src/   # format
```

Generate OpenAPI spec:
```shell
uvx mitmproxy2swagger -i flows-io -o openapi-bbld.yml -p https://api.bbld.io -f flow --examples --headers
```

```
uv run --with pyyaml python filter_methods.py openapi-bbld.yml
```

```
uvx --from datamodel-code-generator datamodel-codegen --input mitmproxy/openapi-bbld.yml --output src/tobb/models/generated.py --input-file-type openapi --openapi-scopes paths
```

```
uv run python -m http.server 8000
```