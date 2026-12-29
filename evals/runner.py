# runner.py
import time
import json 
from pathlib import Path

from strands import Agent
from strands.models.ollama import OllamaModel

from src.tools.market import MarketTool
from src.tools.financial import get_drawdown, get_returns, get_volatility
from evals.hooks import EvaluationHook

DATASET_PATH = Path(__file__).resolve().parents[0] / "datasets" / "cases_v1.jsonl"

# Identical for every model and every tool version, so runs stay comparable.
# num_ctx is explicit because Ollama silently truncates longer prompts.
GENERATION_CONFIG = {
    "temperature": 0.0,
    "max_tokens": 1024,
    "options": {"seed": 42, "num_ctx": 8192},
}

# Stops small models that repeat the same failing tool call forever.
MAX_TURNS = 8

SYSTEM_PROMPT = """
You are a financial research assistant.

Use the available tools to answer financial questions.

Tool selection rules:

- Prefer specialized financial tools for historical
  return, volatility and maximum drawdown when they
  cover the requested asset and period.

- Use market_sql_query for company fundamentals,
  market prices, aggregations, comparisons and joins.

- Use market_sql_query when the specialized tools
  cannot answer the question.

- Use multiple tools when necessary.

- Never invent financial data.

- Respect temporal constraints and avoid
  look-ahead bias.

- If data is unavailable, explain the limitation.
"""

def load_system_prompt(prompt_version: str) -> str:

    if prompt_version == "legacy":
        return SYSTEM_PROMPT

    if prompt_version not in {"v1", "v2"}:
        raise ValueError(
            f"Unknown prompt version: {prompt_version}"
        )

    path = (
        Path(__file__).resolve().parents[1]
        / "prompts"
        / f"finance_{prompt_version}.md"
    )

    return path.read_text(encoding="utf-8").strip()


def load_cases(path: Path) -> list[dict]:
    cases = []
    with open(path, "r") as f:
        for line_number, line in enumerate(f, start=1):     
            line = line.strip()   
            if not line:
                continue
            
            try:
                case = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON at line {line_number}                                 ")
            
            if not isinstance(case, dict):
                raise ValueError(
                    f"Expected a dictionary at line {line_number}"
                )

            
            cases.append(case)
    return cases

def sql_tool_market(version: str = "v1"):
    market = MarketTool(max_rows=100, timeout_seconds=5.0, version=version)
    return market.build_tool()
    
def get_tools(version: str = "v1"):
    return [
        sql_tool_market(version),
        get_returns,
        get_volatility,
        get_drawdown,
    ]

def define_model(
    provider: str = "ollama",
    model_id: str = "qwen3:8b"
):
    provider = provider.lower()

    if provider == "ollama":
        return OllamaModel(
            host="http://localhost:11434",
            model_id=model_id,
            additional_args={"think": False},
            **GENERATION_CONFIG,
        )

    raise ValueError(f"Unsupported provider: {provider}")

def create_agent(
    model,
    hooks: EvaluationHook,
    version: str = "v1",
    *,
    prompt_version: str = "legacy"
) -> Agent:

    return Agent(
        model=model,
        tools=get_tools(version),
        system_prompt=load_system_prompt(prompt_version),
        hooks=[hooks],
        callback_handler=None,
    )


def evaluate_case(result):
    metrics = result.metrics

    usage = metrics.accumulated_usage

    tools_called = list(metrics.tool_metrics.keys())

    return {
        "answer": str(result),
        "tools_called": tools_called,
        "input_tokens": usage.get("inputTokens"),
        "output_tokens": usage.get("outputTokens"),
        "total_tokens": usage.get("totalTokens"),
        "cycles": len(metrics.cycle_durations),
        "stop_reason": result.stop_reason,
    }


def run_case(case: dict, model, version: str = "v1", prompt_version: str = "v1") -> dict:
    """Run one case with a fresh agent and hook, and return its full record."""
    hook = EvaluationHook()
    agent = create_agent(
        model=model,
        hooks=hook,
        version=version,
        prompt_version=prompt_version
    )
    print("PROMPT VERSION:", prompt_version)
    print("ACTIVE SYSTEM PROMPT:")
    print(agent.system_prompt)

    assert agent.system_prompt == load_system_prompt(prompt_version)

    print("--"*20)
    print("before")
    print(json.dumps(agent.messages, indent=2, ensure_ascii=False))
    metrics = {
        "answer": None,
        "tools_called": [],
        "input_tokens": None,
        "output_tokens": None,
        "total_tokens": None,
        "cycles": None,
        "stop_reason": None,
    }
    execution_error = None

    start = time.perf_counter()
    try:
        result = agent(case["question"], limits={"turns": MAX_TURNS})
        print("--"*20)
        print("after")

        print(json.dumps(agent.messages, indent=2, ensure_ascii=False))
        
    except Exception as e:
        execution_error = f"{type(e).__name__}: {e}"
    finally:
        duration = time.perf_counter() - start

    if execution_error is None:
        metrics = evaluate_case(result)

    return {
        "case_id": case["id"],
        "question": case["question"],
        "category": case["category"],
        "difficulty": case["difficulty"],
        "split": case["split"],
        "prompt_version": prompt_version,
        "tool_version": version,
        **metrics,
        "duration_seconds": round(duration, 3),
        "tool_calls": hook.tool_calls,
        "tool_results": hook.tool_results,
        "tool_errors": hook.tool_errors,
        "execution_error": execution_error,
    }
if __name__ == "__main__":

    cases = load_cases(DATASET_PATH)

    selected_ids = [
        "market_003",
        "market_007",
        "market_012",
        "market_015",
    ]

    dev_cases = [
        case for case in cases
        if case["split"] == "dev"
        and case["id"] in selected_ids
    ]

    model = define_model(
        provider="ollama",
        model_id="qwen3:1.7b"
    )

    for case in dev_cases:

        record = run_case(
            case=case,
            model=model,
            version="v1",
            prompt_version="v2"
        )

        print("=" * 60)

        print("CASE ID")
        print(record["case_id"])

        print("QUESTION")
        print(record["question"])

        print("PROMPT VERSION")
        print(record["prompt_version"])

        print("TOOL CALLS")
        print(json.dumps(record["tool_calls"], indent=2))

        print("TOOL RESULTS")
        print(json.dumps(record["tool_results"], indent=2))

        print("ANSWER")
        print(record["answer"])

        print("EXPECTED ANSWER")
        print(case["expected_answer"])

        print("TOTAL TOKENS")
        print(record["total_tokens"])

        print("DURATION")
        print(record["duration_seconds"])

        print("EXECUTION ERROR")
        print(record["execution_error"])