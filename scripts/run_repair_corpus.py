"""Run Quillora's local PDF repair corpus checks."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.repair_corpus import run_repair_corpus


def main():
    parser = argparse.ArgumentParser(
        description="Repair PDFs into temporary files and compare page/text fingerprints."
    )
    parser.add_argument("folder", help="Directory containing representative PDF files")
    parser.add_argument("--report", default="quillora-repair-corpus-report.json",
                        help="JSON report destination (default: current directory)")
    parser.add_argument("--timeout", type=int, default=300,
                        help="Per-file repair timeout in seconds")
    args = parser.parse_args()
    report = run_repair_corpus(args.folder, args.report, args.timeout)
    print(json.dumps(report["summary"], indent=2))
    print(f"Report: {report.get('report_path', args.report)}")
    return 1 if report["summary"]["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
