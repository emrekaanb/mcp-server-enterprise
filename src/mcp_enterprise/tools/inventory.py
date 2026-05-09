"""Inventory-related MCP tools."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field
from sqlalchemy import text

from ..database import session_scope


def register_inventory_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    async def get_stock_level(
        sku: str = Field(..., description="Product SKU."),
    ) -> dict[str, Any]:
        """Return the current stock level for a SKU across all warehouses."""
        async with session_scope() as session:
            result = await session.execute(
                text(
                    """
                    SELECT
                        p.sku,
                        p.name,
                        p.unit_price,
                        SUM(i.quantity) AS total_quantity
                    FROM products p
                    LEFT JOIN inventory i ON i.product_id = p.id
                    WHERE p.sku = :sku
                    GROUP BY p.id
                    """
                ),
                {"sku": sku},
            )
            row = result.mappings().first()
            if row is None:
                return {"found": False, "sku": sku}
            return {"found": True, **dict(row)}

    @mcp.tool()
    async def low_stock_alerts(
        threshold: int = Field(10, ge=0, description="Alert if total quantity is at or below this."),
        limit: int = Field(50, ge=1, le=200),
    ) -> list[dict[str, Any]]:
        """List products whose aggregate stock is at or below the threshold."""
        async with session_scope() as session:
            result = await session.execute(
                text(
                    """
                    SELECT
                        p.sku,
                        p.name,
                        SUM(i.quantity) AS total_quantity
                    FROM products p
                    LEFT JOIN inventory i ON i.product_id = p.id
                    GROUP BY p.id
                    HAVING total_quantity <= :threshold
                    ORDER BY total_quantity ASC
                    LIMIT :limit
                    """
                ),
                {"threshold": threshold, "limit": limit},
            )
            return [dict(r) for r in result.mappings().all()]
