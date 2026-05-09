"""Customer-related MCP tools.

These are deliberately narrow, named, parametrised endpoints rather than
"run any SQL you want". This is the central design choice of an MCP server
for enterprise data: each tool is a contract the LLM can rely on.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field
from sqlalchemy import text

from ..database import session_scope


def register_customer_tools(mcp: FastMCP) -> None:
    """Register all customer-domain tools with the MCP server."""

    @mcp.tool()
    async def get_customer_by_id(
        customer_id: int = Field(..., description="Internal customer id."),
    ) -> dict[str, Any]:
        """Fetch a single customer record by id.

        Returns the customer's identity, contact info, and a count of past orders.
        """
        async with session_scope() as session:
            result = await session.execute(
                text(
                    """
                    SELECT
                        c.id,
                        c.full_name,
                        c.email,
                        c.phone,
                        c.city,
                        c.created_at,
                        (SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.id) AS order_count
                    FROM customers c
                    WHERE c.id = :id
                    """
                ),
                {"id": customer_id},
            )
            row = result.mappings().first()
            if row is None:
                return {"found": False, "customer_id": customer_id}
            return {"found": True, **dict(row)}

    @mcp.tool()
    async def search_customers(
        query: str = Field(..., description="Free-text search over name, email, phone."),
        limit: int = Field(10, ge=1, le=50),
    ) -> list[dict[str, Any]]:
        """Search customers by name, email, or phone (substring match)."""
        like = f"%{query}%"
        async with session_scope() as session:
            result = await session.execute(
                text(
                    """
                    SELECT id, full_name, email, phone, city
                    FROM customers
                    WHERE full_name LIKE :q OR email LIKE :q OR phone LIKE :q
                    ORDER BY full_name
                    LIMIT :limit
                    """
                ),
                {"q": like, "limit": limit},
            )
            return [dict(r) for r in result.mappings().all()]

    @mcp.tool()
    async def top_customers_by_revenue(
        limit: int = Field(10, ge=1, le=100),
        days: int = Field(30, ge=1, le=365, description="Look-back window."),
    ) -> list[dict[str, Any]]:
        """Return the top N customers by total order amount in the last `days`."""
        async with session_scope() as session:
            result = await session.execute(
                text(
                    """
                    SELECT
                        c.id,
                        c.full_name,
                        c.email,
                        SUM(o.total_amount) AS revenue,
                        COUNT(o.id) AS order_count
                    FROM customers c
                    JOIN orders o ON o.customer_id = c.id
                    WHERE o.created_at >= datetime('now', :since)
                    GROUP BY c.id, c.full_name, c.email
                    ORDER BY revenue DESC
                    LIMIT :limit
                    """
                ),
                {"since": f"-{days} days", "limit": limit},
            )
            return [dict(r) for r in result.mappings().all()]
