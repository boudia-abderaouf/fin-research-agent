import json
import time


from src.agent import create_agent 

def load_cases(path):
    with open(path, encoding="utf-8") as f:
        
        return [json.loads(line) for line in f if line.strip()]

def evaluate_case(case):
    agent = create_agent()
    
    start = time.perf_counter()
    
    result = agent(case["question"])
    
    duration = time.perf_counter() - start
    
    metrics = result.metrics
    
    usage = metrics.accumulated_usage

    tools_called = list(metrics.tool_metrics.keys())

    
    return {
        "id": case["id"],
        "question": case["question"],
        "expected_answer": case["expected_answer"],
        "answer":str(result),
        "duration": duration,
        
        "expected_tools": case["expected_tools"],
        "tools_called": tools_called,
        "tools_correct": (
            set(tools_called) == set(case["expected_tools"])
        ),
        
        "duration_seconds": round(duration,3),
        "input_tokens": usage.get("inputTokens"),
        "output_tokens": usage.get("outputTokens"),
        "total_tokens": usage.get("totalTokens"),
        "cycles": len(metrics.cycle_durations)
        
    }
    

def run_baseline():
    cases = load_cases("data/eval_cases.jsonl")
    
    with open("data/baseline_result.jsonl", "w") as f:
        for case in cases:
            print(f"running case {case['id']}")
            try:
                result = evaluate_case(case)
            except Exception as e:
                result = {
                    "id": case["id"],
                    "question": case["question"],
                    "error": str(e)
                }    

            f.write(json.dumps(result)+ "\n")
            f.flush()
            print(result)
            
            
if __name__ == "__main__":
    run_baseline()