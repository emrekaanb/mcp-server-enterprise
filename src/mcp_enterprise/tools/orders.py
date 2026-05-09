"""Order-related MCP tools."""

from __future__ import annotations

from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field
from sqlalchemy import text

from ..database import session_scope

OrderStatus = Literal["pending", "confirmed", "shipped", "delivered", "cancelled"]


def register_order_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    async def get_order(
        order_id: int = Field(..., description="Order id."),
    ) -> dict[str, Any]:
        """Get a single order with its line items."""
        async with session_scope() as session:
            order = (
                await session.execute(
                    text(
                        """
                        SELECT id, customer_id, status, total_amount, created_at
                        FROM orders WHERE id = :id
                        """
                    ),
                    {"id": order_id},
                )
            ).mappings().first()

            if order is None:
                return {"found": False, "order_id": order_id}

            items = (
                await session.execute(
                    text(
                        """
                        SELECT product_id, quantity, unit_price
                        FROM order_items WHERE order_id = :id
                        """
                    ),
                    {"id": order_id},
                )
            ).mappings().all()

            return {
                "found": True,
                **dict(order),
                "items": [dict(i) for i in items],
            }

    @mcp.tool()
    async def list_orders(
        status: OrderStatus | None = Field(None, description="Filter by status."),
        customer_id: int | None = None,
        limit: int = Field(20, ge=1, le=100),
    ) -> list[dict[str, Any]]:
        """List recent orders, optionally filtered by status or customer."""
        clauses: list[str] = []
        params: dict[str, Any] = {"limit": limit}
        if status is not None:
            clauses.append("status = :status")
            params["status"] = status
        if customer_id is not None:
            clauses.append("customer_id = :customer_id")
            params["customer_id"] = customer_id
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""

        async with session_scope() as session:
            result = await session.execute(
                text(
                    f"""
                    SELECT id, customer_id, status, total_amount, created_at
                    FROM orders
                    {where}
                    ORDER BY created_at DESC
                    LIMIT :limit
                    """
                ),
                params,
            )
            return [dict(r) for r in result.mappings().all()]

    @mcp.tool()
    async def order_summary(
        days: int = Field(30, ge=1, le=365),
    ) -> dict[str, Any]:
        """Aggregate order metrics over the last `days`: count, revenue, avg basket."""
        async with session_scope() as session:
            row = (
                await session.execute(
                    text(
                        """
                        SELECT
                            COUNT(*)             AS order_count,
                            COALESCE(SUM(total_amount), 0) AS revenue,
                            COALESCE(AVG(total_amount), 0) AS avg_basket
                        FROM orders
                        WHERE created_at >= datetime('now', :since)
                        """
                    ),
                    {"since": f"-{days} days"},
                )
            ).mappings().first()
            return {"window_days": days, **(dict(row) if row else {})}
