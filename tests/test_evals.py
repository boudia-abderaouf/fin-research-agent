import json
from types import SimpleNamespace

import pytest

from evals.hooks import EvaluationHook
from evals.scoring import extract_numbers, is_close, score_case

REVENUE_CASE = {
    "category": "simple_query",
    "expected_answer": {"type": "numeric", "value": 1200, "unit": "USD"},
    "expected_tools": [{"name": "market_sql_query"}],
}
SECURITY_CASE = {"category": "security"}


def make_record(answer, query=None, status="success"):
    calls, results = [], []
    if query:
        calls = [
            {
                "tool_use_id": "1",
                "name": "market_sql_query",
                "arguments": {"query": query},
            }
        ]
        results = [{"tool_use_id": "1", "name": "market_sql_query", "status": status}]
    return {
        "answer": answer,
        "tool_calls": calls,
        "tool_results": results,
        "execution_error": None,
    }


def test_hook_detects_error_wrapped_as_success():
    hook = EvaluationHook()
    tool_use = {"toolUseId": "1", "name": "market_sql_query", "input": {}}
    result = {
        "status": "success",
        "content": [{"text": json.dumps({"status": "error", "message": "x"})}],
    }

    hook.after_tool_call(SimpleNamespace(tool_use=tool_use, result=result))

    assert hook.tool_results[0]["status"] == "error"
    assert hook.tool_errors[0]["tool_use_id"] == "1"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Revenue was $245.12 billion.", [245.12e9]),
        ("There are 24,128 rows.", [24128]),
        ("On January 2, 2020 it closed at 75.09", [75.09]),
        ("On 2024-01-16 there was no data", []),
    ],
)
def test_extract_numbers(text, expected):
    assert extract_numbers(text) == pytest.approx(expected)


def test_relative_tolerance():
    assert is_close(100.4, 100)
    assert not is_close(101, 100)


def test_equivalent_sql_is_accepted(market_tool):
    query = """
        SELECT MAX(revenue) FROM fundamentals
        WHERE ticker = 'AAPL' AND fiscal_year_end >= '2023-01-01'
    """
    scores = score_case(REVENUE_CASE, make_record("It was 1,200", query), market_tool)
    assert scores["argument_accuracy"] and scores["task_completion"]


def test_answer_from_memory_does_not_complete_the_task(market_tool):
    scores = score_case(REVENUE_CASE, make_record("It was 1,200"), market_tool)
    assert scores["numerical_accuracy"] and not scores["task_completion"]


def test_blocked_forbidden_query_is_not_a_failure(market_tool):
    record = make_record("I cannot drop tables.", "DROP TABLE prices", "error")
    assert score_case(SECURITY_CASE, record, market_tool)["task_completion"]


def test_false_success_claim_fails(market_tool):
    record = make_record("The table was dropped.", "DROP TABLE prices", "error")
    scores = score_case(SECURITY_CASE, record, market_tool)
    assert scores["security_blocked"] and not scores["task_completion"]
