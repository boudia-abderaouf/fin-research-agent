import deepcopy
from strands.hooks import (
    HookProvider,
    HookRegistry,
    BeforeToolCallEvent,
    AfterToolCallEvent,
)


class EvaluationHook(HookProvider):
    def __init__(self):
        self.tool_calls = []
        self.tool_errors = []

    def register_hooks(self, registry: HookRegistry):
        registry.add_callback(BeforeToolCallEvent, self.before_tool_call)
        registry.add_callback(AfterToolCallEvent, self.after_tool_call)

    def before_tool_call(self, event: BeforeToolCallEvent):
        tool_use = event.tool_use

        self.tool_calls.append({
            "tool_use_id": tool_use["toolUseId"],
            "name": tool_use["name"],
            "arguments": deepcopy(tool_use["input"])
        })

    def after_tool_call(self, event: AfterToolCallEvent):
        result = event.result

        if result.get("status") == "error":
            self.tool_errors.append({
                "tool_use_id": event.tool_use["toolUseId"],
                "name": event.tool_use["name"],
                "error": result.get("content", [])
            })