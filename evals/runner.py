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

def sql_tool_market():
    market = MarketTool(max_rows=100, timeout_seconds=5.0)
    return market.build_tool()
    
def get_tools():
    return [
        sql_tool_market(),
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
        )

    raise ValueError(f"Unsupported provider: {provider}")

def create_agent(model, hooks: EvaluationHook) -> Agent:

    return Agent(
        model=model,
        tools=get_tools(),
        system_prompt = SYSTEM_PROMPT,
        hooks= [hooks]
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
        "traces": metrics["traces"]
    }


def run_case(case: dict, model): 
    pass


if __name__ == "__main__":
    cases = load_cases(DATASET_PATH)
    print(f"Loaded {len(cases)} evaluation cases")
    