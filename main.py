from src.agent import create_agent
from src.schemas import FinancialReport

if __name__ == "__main__":
    agent= create_agent()
    response = agent(
        "Calculate the total return of BTC, volatility and drop dawn"
        "using the available tool.",
        structured_output_model=FinancialReport
    )
    
    report= response.structured_output 
    print(report.model_dump_json(indent=4))
