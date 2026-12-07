from src.agents.market_agent import create_market_agent

if __name__ == "__main__":
    agent = create_market_agent()
    result = agent(
        "How many distinct companies are available "
        "in the prices table?"
    )

    print(result)