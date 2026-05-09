# MCP Server for Enterprise Data

A **Model Context Protocol** server (Python, FastMCP) that exposes internal business data — customers, orders, inventory — to LLM clients like Claude Desktop and ChatGPT, so an AI assistant can answer real questions about the business without ever seeing raw SQL credentials.

## Why MCP and not "just an LLM with SQL access"?

Giving an LLM a free-form SQL tool against a production DB is a footgun:

- The schema isn't stable from the model's point of view.
- DML/DDL has to be filtered out at runtime.
- Every quarter you'll find the model has invented a column.
- Permissions are all-or-nothing.

MCP flips this. Each capability is a **named, parametrised, validated tool** — `top_customers_by_revenue(limit, days)`, not "write me a SQL query". The contract is the API surface, and the model can only do what you've explicitly exposed.

## What's exposed

### Tools

| Tool | Domain | Purpose |
|---|---|---|
| `get_customer_by_id` | customers | Fetch one customer + order count |
| `search_customers` | customers | Substring search across name/email/phone |
| `top_customers_by_revenue` | customers | Top-N by revenue over a window |
| `get_order` | orders | Order header + line items |
| `list_orders` | orders | Filter by status / customer |
| `order_summary` | orders | Aggregate KPIs over a window |
| `get_stock_level` | inventory | Stock for a SKU across warehouses |
| `low_stock_alerts` | inventory | Products at or below a threshold |

### Resources

| URI | Purpose |
|---|---|
| `schema://overview` | Plain-text data model description (good first read for the LLM) |
| `snapshot://daily-kpis` | Today's headline KPIs as JSON |

## Architecture

```
src/mcp_enterprise/
├── server.py              ← FastMCP factory + CLI entry point
├── tools/
│   ├── customers.py
│   ├── orders.py
│   └── inventory.py
├── resources/
│   └── reports.py         ← schema overview + daily KPIs
└── database/
    └── connection.py      ← async SQLAlchemy engine + session_scope
```

The DB layer uses **async SQLAlchemy** so a single server can fan out concurrent tool calls. SQLite is the default for portability; swap the URL for PostgreSQL/MSSQL in production.

## Quick start

```bash
# 1. Install
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 2. Seed sample data (50 customers, 200 orders, 10 SKUs)
python scripts/seed_db.py

# 3. Run the server (stdio transport — what Claude Desktop expects)
mcp-enterprise
# or:  python -m mcp_enterprise.server
```

## Connecting Claude Desktop

Copy the relevant block from `claude_desktop_config.example.json` into your Claude Desktop config:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

Then restart Claude Desktop. You'll see the `enterprise` server in the tools menu, with all eight tools and both resources available to the model.

## Connecting other clients

Any MCP-compatible client works. With the official Python `mcp` SDK:

```python
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    params = StdioServerParameters(command="python", args=["-m", "mcp_enterprise.server"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print([t.name for t in tools.tools])

asyncio.run(main())
```

## Pointing at a real database

```bash
export MCP_ENTERPRISE_DB_URL="postgresql+asyncpg://user:pass@host/dbname"
mcp-enterprise
```

The tools use parameterised queries throughout — no string concatenation — so user-controlled input is safe even when the LLM is the "user".

## Testing

```bash
pytest -v
```

The smoke test seeds a temporary DB and exercises the tool registration path.

## Roadmap

- [ ] Auth / per-tenant scopes
- [ ] Mutation tools (`create_order`, `update_stock`) gated behind a confirmation flow
- [ ] Streaming HTTP transport for non-Desktop clients
- [ ] OpenTelemetry traces per tool call

## License

MIT
