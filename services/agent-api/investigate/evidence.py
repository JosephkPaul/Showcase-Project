"""What one investigation may see, and a list of everything it has seen."""

from langchain.tools import BaseTool
from langchain_core.tools import StructuredTool

from investigate.case import Warning

# What the driver filled in besides the text.
FACTS = ("received", "miles", "crash", "fire", "injured")


class Evidence:
    """Ties the tools of the evidence server to one warning.

    The vehicle, the part and the day are filled in here and hidden from the language model. So it
    cannot look into the future, and a planted instruction cannot send it to other data.
    """

    def __init__(self, tools: list[BaseTool], warning: Warning):
        self.warning = warning
        self.complaints: dict[str, str] = {}
        self.facts: dict[str, dict] = {}
        self.recalls: dict[str, dict] = {}
        # Complaints with planted instructions. The person sees them, the language model does not.
        self.set_aside: dict[str, str] = {}
        self._tools = {tool.name: tool for tool in tools}
        self._fixed = warning.model_dump(mode="json")

    async def use(self, name: str, **arguments) -> dict:
        """Calls a tool and remembers which complaints and recalls it returned."""
        tool = self._tools[name]
        fixed = {k: v for k, v in self._fixed.items() if k in tool.args_schema["properties"]}
        call = {"type": "tool_call", "id": name, "name": name, "args": {**arguments, **fixed}}
        message = await tool.ainvoke(call)
        if message.status == "error":
            raise RuntimeError(f"{name}: {message.text}")
        found = message.artifact["structured_content"]
        for complaint in found.get("complaints", []):
            number = complaint["complaint_id"]
            if number not in self.set_aside:
                self.complaints[number] = complaint["text"]
                self.facts[number] = {fact: complaint.get(fact) for fact in FACTS}
        for recall in found.get("recalls", []):
            where = arguments.get("where", "this vehicle")
            self.recalls[recall["campaign"]] = {**recall, "where": where}
        return found

    def tools(self, *names: str) -> list[StructuredTool]:
        """The tools as a language model sees them, without the hidden arguments."""
        return [self._for_model(self._tools[name]) for name in names or self._tools]

    def _for_model(self, tool: BaseTool) -> StructuredTool:
        async def run(**arguments) -> dict:
            return await self.use(tool.name, **arguments)

        schema = dict(tool.args_schema)
        schema["properties"] = {
            k: v for k, v in schema["properties"].items() if k not in self._fixed
        }
        schema["required"] = [k for k in schema.get("required", []) if k not in self._fixed]
        return StructuredTool(
            name=tool.name, description=tool.description, args_schema=schema, coroutine=run
        )
