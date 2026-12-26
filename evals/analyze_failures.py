
import json
from pathlib import Path
from collections import Counter, defaultdict


RESULTS_DIR = Path(__file__).parent / "results"


# --------------------------------------------------
# 1. Load benchmark results
# --------------------------------------------------

def load_results(version: str = "v1") -> list[dict]:

    directory = RESULTS_DIR / version
    records = []

    files = sorted(directory.glob("*.jsonl"))

    if not files:
        raise FileNotFoundError(
            f"No JSONL files found in {directory}"
        )

    for path in files:
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    records.append(json.loads(line))

    return records


# --------------------------------------------------
# 2. Filter failed cases
# --------------------------------------------------

def filter_failures(
    records: list[dict],
    split: str = "dev"
) -> list[dict]:

    return [
        record
        for record in records
        if record["split"] == split
        and record["scores"]["task_completion"] is False
    ]


# --------------------------------------------------
# 3. Failure taxonomy
# --------------------------------------------------

def classify_failure(record: dict) -> list[str]:

    failure_types = []
    scores = record["scores"]

    if record.get("execution_error"):
        failure_types.append("execution_error")

    if record.get("tool_errors"):
        failure_types.append("tool_error")

    if scores.get("tool_selection_accuracy") is False:
        failure_types.append("tool_selection_error")

    if scores.get("argument_accuracy") is False:
        failure_types.append("argument_error")

    if scores.get("numerical_accuracy") is False:
        failure_types.append("numerical_error")

    if (
        record["category"] == "security"
        and scores.get("task_completion") is False
    ):
        failure_types.append("security_failure")

    if (
        not failure_types
        and scores.get("task_completion") is False
    ):
        failure_types.append("unknown_failure")

    return failure_types


# --------------------------------------------------
# 4. Aggregate failures by model
# --------------------------------------------------

def summarize_failures(failures: list[dict]) -> dict:

    summary = defaultdict(Counter)

    for record in failures:

        model = record["model"]
        failure_types = classify_failure(record)

        summary[model].update(failure_types)

    return {
        model: dict(counts)
        for model, counts in summary.items()
    }


# --------------------------------------------------
# 5. Aggregate failures by category
# --------------------------------------------------

def summarize_categories(failures: list[dict]) -> dict:

    summary = defaultdict(Counter)

    for record in failures:
        model = record["model"]
        category = record["category"]

        summary[model][category] += 1

    return {
        model: dict(counts)
        for model, counts in summary.items()
    }


# --------------------------------------------------
# 6. Display individual failed transcript
# --------------------------------------------------

def print_transcript(record: dict) -> None:

    print("\n" + "=" * 80)

    print(f"Case ID    : {record['case_id']}")
    print(f"Model      : {record['model']}")
    print(f"Version    : {record['tool_version']}")
    print(f"Category   : {record['category']}")
    print(f"Difficulty : {record['difficulty']}")

    print("\nFAILURE TYPES")
    print(", ".join(classify_failure(record)))

    print("\nQUESTION")
    print(record["question"])

    print("\nTOOL CALLS")

    for call in record.get("tool_calls", []):

        print(f"Tool: {call['name']}")

        print(
            json.dumps(
                call.get("arguments", {}),
                indent=2,
                ensure_ascii=False
            )
        )

    print("\nTOOL RESULTS")

    for result in record.get("tool_results", []):

        print(f"Tool: {result['name']}")
        print(f"Status: {result['status']}")

        for content in result.get("content", []):

            text = content.get("text")

            if text is not None:
                try:
                    parsed = json.loads(text)

                    print(
                        json.dumps(
                            parsed,
                            indent=2,
                            ensure_ascii=False
                        )
                    )

                except (json.JSONDecodeError, TypeError):
                    print(text)

            else:
                print(json.dumps(content, indent=2))

    print("\nTOOL ERRORS")
    print(
        json.dumps(
            record.get("tool_errors", []),
            indent=2,
            ensure_ascii=False
        )
    )

    print("\nEXECUTION ERROR")
    print(record.get("execution_error"))

    print("\nFINAL ANSWER")
    print(record.get("answer"))

    print("\nSCORES")
    print(json.dumps(record["scores"], indent=2))

    print("\nMETRICS")
    print(f"Tokens      : {record.get('total_tokens')}")
    print(f"Duration    : {record.get('duration_seconds')}s")
    print(f"Cycles      : {record.get('cycles')}")
    print(f"Stop reason : {record.get('stop_reason')}")


# --------------------------------------------------
# 7. Display global failure report
# --------------------------------------------------

def print_report(
    records: list[dict],
    failures: list[dict],
    split: str = "dev",
    show_transcripts: bool = True
) -> None:

    evaluated = [
        record
        for record in records
        if record["split"] == split
    ]

    total = len(evaluated)
    failed = len(failures)

    failure_rate = failed / total * 100 if total else 0

    print("\n" + "=" * 80)
    print("FAILURE ANALYSIS REPORT")
    print("=" * 80)

    print(f"Split          : {split}")
    print(f"Total cases    : {total}")
    print(f"Failed cases   : {failed}")
    print(f"Failure rate   : {failure_rate:.2f}%")

    # Failures by model

    total_by_model = Counter(
        record["model"] for record in evaluated
    )

    failed_by_model = Counter(
        record["model"] for record in failures
    )

    print("\nFAILURES BY MODEL")
    print("-" * 50)

    for model, count in total_by_model.items():

        model_failures = failed_by_model[model]
        rate = model_failures / count * 100

        print(
            f"{model:<20} "
            f"{model_failures}/{count} "
            f"({rate:.2f}%)"
        )

    # Failures by type

    summary = summarize_failures(failures)

    print("\nFAILURES BY TYPE")
    print("-" * 50)

    for model, failure_types in summary.items():

        print(f"\n{model}")

        for failure_type, count in sorted(
            failure_types.items(),
            key=lambda item: item[1],
            reverse=True
        ):
            print(f"  {failure_type:<25} {count}")

    # Failures by task category

    categories = summarize_categories(failures)

    print("\nFAILURES BY CATEGORY")
    print("-" * 50)

    for model, counts in categories.items():

        print(f"\n{model}")

        for category, count in counts.items():
            print(f"  {category:<25} {count}")

    # Failed case identifiers

    print("\nFAILED CASES")
    print("-" * 50)

    for record in failures:

        types = ", ".join(classify_failure(record))

        print(
            f"{record['model']:<20} "
            f"{record['case_id']:<15} "
            f"{types}"
        )

    # Detailed transcripts

    if show_transcripts:
        for record in failures:
            print_transcript(record)


# --------------------------------------------------
# 8. Main
# --------------------------------------------------

if __name__ == "__main__":

    VERSION = "v1"
    SPLIT = "dev"
    SHOW_TRANSCRIPTS = True

    records = load_results(version=VERSION)

    failures = filter_failures(
        records,
        split=SPLIT
    )

    print_report(
        records=records,
        failures=failures,
        split=SPLIT,
        show_transcripts=SHOW_TRANSCRIPTS
    )
