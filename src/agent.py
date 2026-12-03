from strands import Agent 
from strands.models.ollama import OllamaModel 
from src.tools.financial import get_returns, get_volatility, get_drawdown



def create_agent():
    model = OllamaModel(host="http://localhost:11434",
                        model_id="qwen3:8b",
                        additional_args={"think": False}
    )
    return Agent(model=model,
                  system_prompt=(
                        "You are an expert in finance. "
                        "Use the available tools to calculate financial metrics. "
                        "Never invent financial data."),
                tools=[
                    get_returns,
                    get_volatility,
                    get_drawdown]
                )

