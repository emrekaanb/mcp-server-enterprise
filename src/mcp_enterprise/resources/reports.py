"""MCP resources: read-only documents an LLM client can request directly.

Resources differ from tools — clients can list and fetch them without the
LLM having to "decide" to call a tool. They're a good fit for static
schema documentation, dashboards, KPI snapshots, etc.
"""

from __future__ import annotations

import json

from mcp.server.fastmcp import FastMCP
from sqlalchemy import text

from .. import __version__
from ..database import session_scope


def register_resources(mcp: FastMCP) -> None:

    @mcp.resource("schema://overview")
    async def schema_overview() -> str:
        """Plain-text description of the enterprise data model. Useful as
        context the LLM can pull before composing tool calls."""
        return (
            "Enterprise data model:\n"
            "- customers(id, full_name, email, phone, city, created_at)\n"
            "- products(id, sku, name, unit_price)\n"
            "- inventory(id, product_id, warehouse_id, quantity)\n"
            "- orders(id, customer_id, status, total_amount, created_at)\n"
            "- order_items(id, order_id, product_id, quantity, unit_price)\n"
            "Order status enum: pending | confirmed | shipped | delivered | cancelled.\n"
        )

    @mcp.resource("snapshot://daily-kpis")
    async def daily_kpis() -> str:
        """Today's headline KPIs as JSON. Ideal for kicking off a chat with context."""
        async with session_scope() as session:
            today_orders = (
                await session.execute(
                    text(
                        """
                        SELECT COUNT(*) AS c, COALESCE(SUM(total_amount), 0) AS revenue
                        FROM orders WHERE date(created_at) = date('now')
                        """
                    )
                )
            ).mappings().first()
            new_customers = (
                await session.execute(
                    text("SELECT COUNT(*) AS c FROM customers WHERE date(created_at) = date('now')")
                )
            ).scalar()

        return json.dumps(
            {
                "version": __version__,
                "orders_today": (today_orders or {}).get("c", 0),
                "revenue_today": float((today_orders or {}).get("revenue", 0) or 0),
                "new_customers_today": new_customers or 0,
            },
            indent=2,
        )
