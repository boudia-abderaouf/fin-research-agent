import json
from copy import deepcopy

from strands.hooks import (
    AfterToolCallEvent,
    BeforeToolCallEvent,
    HookProvider,
    HookRegistry,
)


def get_tool_status(result: dict) -> str:
    """Return the real status of a tool result ("success" or "error").

    MarketTool reports SQL errors as {"status": "error", ...} without a
    "content" key. Strands serializes such a dict to JSON and labels the call
    "success", so the status inside the payload has to be read as well.
    """
    if result.get("status") == "error":
        return "error"

    for block in result.get("content", []):
        try:
            payload = json.loads(block.get("text", ""))
        except (TypeError, ValueError):
            continue

        if isinstance(payload, dict) and payload.get("status") == "error":
            return "error"

    return "success"


class EvaluationHook(HookProvider):
    """Records tool calls, results and errors, linked by tool_use_id."""

    def __init__(self):
        self.tool_calls = []
        self.tool_results = []
        self.tool_errors = []

    def register_hooks(self, registry: HookRegistry):
        registry.add_callback(BeforeToolCallEvent, self.before_tool_call)
        registry.add_callback(AfterToolCallEvent, self.after_tool_call)

    def before_tool_call(self, event: BeforeToolCallEvent):
        tool_use = event.tool_use

        self.tool_calls.append(
            {
                "tool_use_id": tool_use["toolUseId"],
                "name": tool_use["name"],
                "arguments": deepcopy(tool_use["input"]),
            }
        )

    def after_tool_call(self, event: AfterToolCallEvent):
        tool_use_id = event.tool_use["toolUseId"]
        name = event.tool_use["name"]
        status = get_tool_status(event.result)
        content = deepcopy(event.result.get("content", []))

        self.tool_results.append(
            {
                "tool_use_id": tool_use_id,
                "name": name,
                "status": status,
                "content": content,
            }
        )

        if status == "error":
            self.tool_errors.append(
                {"tool_use_id": tool_use_id, "name": name, "error": content}
            )
