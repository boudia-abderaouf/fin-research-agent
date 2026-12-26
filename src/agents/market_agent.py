from strands import Agent
from strands.models.ollama import OllamaModel

from src.tools.financial import get_drawdown, get_returns, get_volatility
from src.tools.market import MarketTool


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


def sql_tool_market():
    market = MarketTool(max_rows=100, timeout_seconds=5.0)
    sql_tool = market.build_tool()
    return sql_tool


def get_tools():
    return [
        sql_tool_market(),
        get_returns,
        get_volatility,
        get_drawdown,
    ]


def create_market_agent(model_id: str = "qwen3:8b"):

    model = OllamaModel(
        host="http://localhost:11434",
        model_id=model_id,
        additional_args={"think": False},
    )

    return Agent(
        model=model,
        tools=get_tools(),
        system_prompt=SYSTEM_PROMPT,
    )


if __name__ == "__main__":
    import json

    tools = get_tools()
    for registered_tool in tools:
        print(json.dumps(registered_tool.tool_spec, indent=4))
