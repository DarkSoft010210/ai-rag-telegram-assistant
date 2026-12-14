"""Run synthetic acceptance questions through the actual API matching logic."""

import json
from collections import Counter
from pathlib import Path

from src.support import SupportDesk

CASES = Path(__file__).resolve().parents[1] / "tests" / "acceptance.json"


def evaluate() -> Counter:
    engine = SupportDesk()
    counts = Counter()
    for case in json.loads(CASES.read_text(encoding="utf-8")):
        result = engine.resolve(case["question"], case["lang"])
        actual = result.get("source", {}).get("id", "operator")
        expected = case["expected"]
        if actual == expected:
            counts["answered" if actual != "operator" else "escalated"] += 1
        else:
            counts["missed" if actual == "operator" else "wrong_answer"] += 1
            print(f"{case['question']} | expected {expected}, got {actual} ({result.get('reason', '')})")
    return counts


if __name__ == "__main__":
    summary = evaluate()
    print(dict(summary))
    if summary["wrong_answer"] or summary["missed"]:
        raise SystemExit(1)
