import argparse
import json
from pathlib import Path

import requests


def raise_with_detail(response: requests.Response) -> None:
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text
        raise SystemExit(
            f"Request failed with {response.status_code} {response.reason}:\n"
            f"{json.dumps(detail, indent=2) if isinstance(detail, dict) else detail}"
        ) from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an end-to-end extraction demo.")
    parser.add_argument("file", type=Path, help="Path to a PDF, DocX, or TXT contract.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="FastAPI base URL.")
    args = parser.parse_args()

    if not args.file.exists():
        raise SystemExit(f"File not found: {args.file}")

    with args.file.open("rb") as handle:
        response = requests.post(
            f"{args.base_url}/api/extract",
            files={"file": (args.file.name, handle)},
            timeout=180,
        )
    raise_with_detail(response)
    extraction = response.json()
    document_id = extraction["metadata"]["document_id"]

    print("Created extraction:")
    print(json.dumps(extraction["metadata"], indent=2))

    retrieved = requests.get(
        f"{args.base_url}/api/extractions/{document_id}",
        timeout=30,
    )
    raise_with_detail(retrieved)
    print("\nRetrieved clauses:")
    clauses = retrieved.json()["clauses"]
    print(json.dumps(clauses, indent=2))

    listed = requests.get(
        f"{args.base_url}/api/extractions",
        params={"limit": 10, "offset": 0},
        timeout=30,
    )
    raise_with_detail(listed)
    print("\nExtraction list:")
    print(json.dumps(listed.json(), indent=2))


if __name__ == "__main__":
    main()
