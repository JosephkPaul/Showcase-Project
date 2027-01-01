# Decision 16: one MCP server for all evidence, and hidden arguments

**Decision:** the agents reach the data only through an MCP server of our own. It has three tools, and all three can only read. The vehicle, the part and the day are filled in by code and are invisible to the language model.

MCP, the Model Context Protocol, is an open standard for offering tools to language models. A tool written once works with every agent and every chat program that speaks MCP.

| Tool | Question | Source |
| --- | --- | --- |
| `count_complaints` | How many, how recent, how serious? Also for the model years around it | SQL |
| `read_complaints` | What did drivers write? With certain words, if wanted | SQL |
| `find_recalls` | Which past recalls describe such a failure, for this vehicle or others? | The search from [decision 14](0014-filter-rewrite-then-search-both-ways.md) |

## What we compared

| Way | Good | Bad |
| --- | --- | --- |
| The ready-made MCP servers of Databricks | No code | They offer whole tables and indexes. The model would write its own SQL or filters, and could look past the day of the warning |
| Python functions inside the agent | Least code | Only this one program can use them, and the agent needs the rights to the database |
| **Our own MCP server** | Any agent can use it. The agent itself has no access to the database | One more service to run |

## Why

- **Tools match the questions of an investigator,** not the tables. The model does not have to know how our data is stored.
- **What the model must not choose, it does not see.** The server needs seven arguments to read complaints. The agent shows the language model only two: the words to look for and how many. The rest comes from the warning. So a confused model cannot mix up two vehicles, and a hidden instruction in a complaint cannot send it to other data.
- **Values travel apart from the SQL.** They are sent as parameters, so a value can never become a command.
- **Errors tell nothing about the inside.** The caller learns that a tool failed. The reason goes to the log.
- **Only known addresses are answered.** The server checks the host name of each call. So a web page cannot trick a browser on the same network into calling it.

## What it costs

- **The MCP support in LangChain is new** and marked as beta, so its interface may change. We use it in two places only.
- **Each call takes a little longer** than a function in the same program. Compared with the seconds that a language model needs, this does not matter.
- **The server has no sign-in of its own yet.** It is reachable only from the other services, or it runs for one person on their own computer. Before it is opened to others, it needs one. The MCP standard describes how, with OAuth.

## Does the promise hold?

An open standard is worth something only if a second program uses it. So we tried our three tools with two programs that have nothing to do with our agents. No line in the tools had to change. Only the start is different: [`python -m evidence`](../stage-5-agents.md#7-run-it-yourself) runs the server for one person, with their own sign-in.

- **A small program with nothing but the official MCP client** asked about the engine of the 2026 Honda Odyssey, as if it were December 1, 2026. After 6 seconds it had the list of tools, and after 17 seconds all answers from the real tables: 48 complaints, 40 of them from the last three months, the words of ten drivers, and seven past recalls, two of them of this vehicle.
- **Claude Code,** an AI assistant for programmers, starts the server with the command from the guide and reports "Connected". We checked only the connection and did not ask it about a vehicle.

## When to choose differently

If one program uses the tools and nobody else ever will, plain functions are enough. For free exploration of data by an employee with their own rights, the servers of Databricks are the better choice.

## Sources

- [Model Context Protocol: specification](https://modelcontextprotocol.io/specification/latest) and its [security best practices](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [LangChain: Model Context Protocol](https://docs.langchain.com/oss/python/langchain/mcp)
- [Databricks: managed MCP servers](https://docs.databricks.com/aws/en/agents/mcp/managed-mcp)
