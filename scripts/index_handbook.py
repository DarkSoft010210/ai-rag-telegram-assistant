"""Fit character trigram IDF on the handbook examples and export a small portable index."""

import argparse
import json
from functools import partial

from sklearn.feature_extraction.text import TfidfVectorizer

from src.support import DOCS, grams, load_book, sample_rows


def build_index(book: dict) -> str:
    ids = [row["id"] for row in book["articles"]]
    if len(set(ids)) != len(ids) or len(ids) < 2:
        raise ValueError("Expected at least two unique article IDs")
    analyzer = partial(grams, stop=set(book["stop"]))
    samples = [question for _, question in sample_rows(book)]
    model = TfidfVectorizer(analyzer=analyzer, binary=True)
    model.fit(samples)
    weights = {str(key): round(float(weight), 6) for key, weight in zip(
        model.get_feature_names_out(), model.idf_, strict=True
    )}
    index = {"revision": book["revision"], "examples": len(samples), "idf": weights}
    return json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the saved weights are outdated.")
    args = parser.parse_args()
    path = DOCS / "weights.json"
    content = build_index(load_book())
    if args.check:
        if path.read_text(encoding="utf-8") != content:
            raise SystemExit("Index needs rebuilding. Run python -m scripts.index_handbook")
    else:
        path.write_text(content, encoding="utf-8", newline="\n")
    obj = json.loads(content)
    print(f"{obj['examples']} questions, {len(obj['idf'])} trigrams. Revision {obj['revision']}.")


if __name__ == "__main__":
    main()
