"""Entry point for the MCP Enterprise server.

Run via:
    mcp-enterprise                # stdio transport (for Claude Desktop)
    python -m mcp_enterprise.server
"""

from __future__ import annotations

import logging

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from .resources import register_resources
from .tools import (
    register_customer_tools,
    register_inventory_tools,
    register_order_tools,
)

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger(__name__)


def build_server() -> FastMCP:
    """Build and configure the FastMCP instance.

    Kept as a separate factory so tests can construct a fresh server
    without spawning a transport.
    """
    mcp = FastMCP(
        name="mcp-enterprise",
        instructions=(
            "This server exposes internal enterprise data: customers, orders, "
            "inventory, and KPI snapshots. Use named tools for narrow lookups "
            "and prefer aggregate tools (top_customers_by_revenue, order_summary) "
            "over running ad-hoc queries."
        ),
    )

    register_customer_tools(mcp)
    register_order_tools(mcp)
    register_inventory_tools(mcp)
    register_resources(mcp)

    return mcp


def main() -> None:
    """CLI entry point. Uses stdio transport, which is what Claude Desktop expects."""
    log.info("Starting MCP Enterprise server (stdio)")
    server = build_server()
    server.run()


if __name__ == "__main__":
    main()
