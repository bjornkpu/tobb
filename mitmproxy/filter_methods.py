#!/usr/bin/env python3
"""Filter OpenAPI spec to only include specific HTTP methods."""

import sys
from pathlib import Path

import yaml

# Methods to keep
ALLOWED_METHODS = {"get", "put", "post", "delete", "patch"}


def filter_methods(openapi_file: Path) -> None:
    """Remove HTTP methods not in ALLOWED_METHODS from OpenAPI spec."""
    with open(openapi_file, encoding="utf-8") as f:
        spec = yaml.safe_load(f)

    if "paths" not in spec:
        print("No paths found in OpenAPI spec")
        return

    removed_count = 0
    for path, path_item in spec["paths"].items():
        # Get all HTTP methods in this path
        methods_in_path = [
            method
            for method in path_item.keys()
            if method
            in {
                "get",
                "put",
                "post",
                "delete",
                "patch",
                "head",
                "options",
                "trace",
                "connect",
            }
        ]

        # Remove disallowed methods
        for method in methods_in_path:
            if method.lower() not in ALLOWED_METHODS:
                del path_item[method]
                removed_count += 1
                print(f"Removed {method.upper()} from {path}")

    # Write back
    with open(openapi_file, "w", encoding="utf-8") as f:
        yaml.dump(
            spec, f, default_flow_style=False, sort_keys=False, allow_unicode=True
        )

    print(f"\nFiltered OpenAPI spec: removed {removed_count} method(s)")
    print(f"Allowed methods: {', '.join(m.upper() for m in sorted(ALLOWED_METHODS))}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python filter_methods.py <openapi-file.yml>")
        sys.exit(1)

    openapi_file = Path(sys.argv[1])
    if not openapi_file.exists():
        print(f"Error: {openapi_file} not found")
        sys.exit(1)

    filter_methods(openapi_file)
