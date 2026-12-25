import json
from src.agents.market_agent import create_market_agent
from evals.tool_selection import extract_tool_calls

questions = [
    "What is the historical total return of BTC?",
    "What is the historical volatility of BTC?",
    # "What is the maximum drawdown of BTC?",
    # "How many companies are available in the prices table?",
    # "What is Apple's net profit margin for fiscal year 2024?",
    # "What are the historical return and maximum drawdown of BTC?"
]

if __name__ == "__main__":
    for question in questions:
        agent = create_market_agent()
        result = agent(question)
        print("\Result Agent:")
        
        print(result)
        metrics = result.metrics.get_summary()
        tool_metrics = metrics.get("tool_usage", {})

        tool_calls = extract_tool_calls(agent)

        print("\nTOOL CALLS:")

        print(json.dumps(tool_calls, indent=4, default=str))

        print("\nMETRICS:")

        print(json.dumps(metrics, indent=4, default=str))

