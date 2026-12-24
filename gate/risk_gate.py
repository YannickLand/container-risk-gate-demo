"""Thin wrapper that turns the factsheet of a changed Compose file into a pass or fail verdict.

    python risk_gate.py --fail-at Significant --head HEAD.json [--base BASE.json] [--name FILE]

Policy (fixed before the first run):
  - Invalid input or missing output: a factsheet that is absent, empty, unparsable, or without services is an error (exit status 2); the gate fails closed.
  - Threshold equality: an attack action whose risk level is equal to or above the threshold counts as a finding.
  - Pre-existing findings: a finding (service and technique) that also reaches the threshold in the base revision is reported as pre-existing and does not fail the job;
    only new findings fail it (exit status 1). Without a base factsheet every finding is new.
  - Verdict: exit status 0 when there is no new finding.
The tool's own exit status reports errors only (Card Q3.2, prediction 2); this wrapper is the only place that evaluates risk levels.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LEVELS = ["Negligible", "Minor", "Moderate", "Significant", "Major"]


def as_list(value):
    return value if isinstance(value, list) else [value]


def load(path: str | None, required: bool) -> dict | None:
    if path is None:
        return None
    target = Path(path)
    if not target.exists() or target.stat().st_size == 0:
        if required:
            raise ValueError(f"factsheet {path} is missing or empty")
        return None
    try:
        document = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"factsheet {path} is not valid JSON: {error}") from error
    if not isinstance(document, dict) or not document:
        raise ValueError(f"factsheet {path} contains no services")
    return document


def findings(document: dict, threshold: int) -> dict[tuple[str, str], str]:
    out: dict[tuple[str, str], str] = {}
    for service, data in document.items():
        for action in data.get("PossibleAttackActions", []):
            technique = action["csro:appliesTechnique"]["@id"].split(":", 1)[1]
            for impact in as_list(action["csro:causesImpact"]):
                level = impact["csro:indicates"]["csro:hasRiskLevel"]["rdfs:label"]
                if level in LEVELS and LEVELS.index(level) >= threshold:
                    key = (service, technique)
                    if key not in out or LEVELS.index(level) > LEVELS.index(out[key]):
                        out[key] = level
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fail-at", default="Significant", choices=LEVELS)
    parser.add_argument("--head", required=True)
    parser.add_argument("--base")
    parser.add_argument("--name", default="compose file")
    args = parser.parse_args()
    threshold = LEVELS.index(args.fail_at)
    try:
        head = load(args.head, required=True)
        base = load(args.base, required=False)
    except ValueError as error:
        print(f"ERROR {args.name}: {error}")
        return 2
    current = findings(head, threshold)
    previous = findings(base, threshold) if base else {}
    new = {k: v for k, v in current.items() if k not in previous}
    for (service, technique), level in sorted(current.items()):
        status = "NEW" if (service, technique) in new else "pre-existing"
        print(f"{status} {args.name}: service {service}, {technique}, risk level {level}")
    if new:
        print(f"FAIL {args.name}: {len(new)} new finding(s) at or above {args.fail_at}")
        return 1
    print(f"PASS {args.name}: no new finding at or above {args.fail_at}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
