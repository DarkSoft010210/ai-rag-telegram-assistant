"""Export the standalone support contract as UTF-8. No running server is required."""

import json
import sys
from pathlib import Path

from src.support_api import create_app

OUTPUT = Path(__file__).resolve().parents[1] / "examples" / "support.openapi.json"


def main() -> None:
    document = json.dumps(create_app().openapi(), ensure_ascii=False, indent=2) + "\n"
    if sys.argv[1:] == ["--check"]:
        if OUTPUT.read_text(encoding="utf-8") != document:
            raise SystemExit("Regenerate the example using python -m scripts.export_support_api")
        print("Support API matches the checked-in OpenAPI contract.")
    elif not sys.argv[1:]:
        OUTPUT.write_text(document, encoding="utf-8", newline="\n")
        print(f"Wrote {OUTPUT.name}")
    else:
        raise SystemExit("Usage: python -m scripts.export_support_api [--check]")


if __name__ == "__main__":
    main()
