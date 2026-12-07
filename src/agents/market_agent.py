from strands import Agent
from strands.models.ollama import OllamaModel 

from src.tools.market import MarketTool 

def sql_tool_market():
    market = MarketTool(
        max_rows = 100,
        timeout_seconds=5.0   
    )
    sql_tool = market.build_tool()
    return sql_tool

def create_market_agent():
    model = OllamaModel(host="http://localhost:11434",
                        model_id="qwen3:8b",
                        additional_args={"think": False}
                        )

    return Agent(model=model,
        tools=[sql_tool_market()],
        system_prompt="""
        You are a financial research assistant.

        Use the available tools to answer questions
        about historical market prices and company
        financial fundamentals.

        Never invent financial data.
        Respect temporal constraints.
        If data is unavailable, explain the limitation.
        """
    )    