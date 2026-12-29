def extract_tool_calls(agent):
    tool_calls = []

    for message in agent.messages:
        for content in message.get("content", []):
            if "toolUse" in content:
                tool_use = content["toolUse"]

                tool_calls.append(
                    {"name": tool_use["name"], "arguments": tool_use["input"]}
                )

    return tool_calls
