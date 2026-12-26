"""Run the benchmark, save JSONL records and print a summary.

python -m evals.benchmark --version v1
python -m evals.benchmark --version v1 --report-only --split dev
"""

import argparse
import json
from pathlib import Path

from evals.runner import DATASET_PATH, define_model, load_cases, run_case
from evals.scoring import METRICS, score_case
from src.tools.market import MarketTool

RESULTS_DIR = Path(__file__).resolve().parent / "results"
MODELS = ["qwen3:1.7b", "qwen3:4b", "qwen3.5:9b"]


def results_path(version: str, model_id: str) -> Path:
    return RESULTS_DIR / version / f"{model_id.replace(':', '_')}.jsonl"


def save_jsonl(path: Path, records: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_benchmark(version: str, model_id: str, cases: list[dict]):
    model = define_model(model_id=model_id)
    market = MarketTool()

    # Loads the model in memory, so the first case is not slower than the others.
    run_case(cases[0], model, version)

    records = []
    for case in cases:
        record = run_case(case, model, version)
        record["model"] = model_id
        record["tool_version"] = version
        record["scores"] = score_case(case, record, market)
        records.append(record)
        print(f"{version} {model_id} {case['id']} done", flush=True)

    save_jsonl(results_path(version, model_id), records)


def summarize(records: list[dict]) -> dict:
    summary = {}
    for metric in METRICS:
        values = [r["scores"][metric] for r in records]
        values = [v for v in values if v is not None]
        summary[metric] = f"{sum(values)}/{len(values)}"

    summary["tool_errors"] = sum(len(r["tool_errors"]) for r in records)
    summary["execution_errors"] = sum(bool(r["execution_error"]) for r in records)
    summary["mean_tokens"] = round(
        sum(r["total_tokens"] or 0 for r in records) / len(records)
    )
    summary["mean_seconds"] = round(
        sum(r["duration_seconds"] for r in records) / len(records), 2
    )
    return summary


def print_report(version: str, split: str):
    """Print a Markdown table with one row per model."""
    header = None
    for model_id in MODELS:
        records = load_cases(results_path(version, model_id))
        if split != "all":
            records = [r for r in records if r["split"] == split]
        summary = summarize(records)

        if header is None:
            header = ["model", *summary]
            print(f"\nTool {version}, split {split}\n")
            print("| " + " | ".join(header) + " |")
            print("|" + "---|" * len(header))
        print("| " + " | ".join([model_id, *map(str, summary.values())]) + " |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["v1", "v2"], required=True)
    parser.add_argument("--split", choices=["dev", "holdout", "all"], default="all")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()

    if not args.report_only:
        for model_id in MODELS:
            run_benchmark(args.version, model_id, load_cases(DATASET_PATH))

    print_report(args.version, args.split)
