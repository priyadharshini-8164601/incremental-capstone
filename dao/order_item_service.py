"""OrderItem service contract and in-memory / SQL Server implementations."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pyodbc

from dao.database_context import DatabaseContext
from entity.menu_item import MenuItem
from entity.order_item import OrderItem
from util.db_connection import DBConnection


class IOrderItemService(ABC):
    """Abstract service contract for OrderItem CRUD operations."""

    @abstractmethod
    def get_order_item_by_id(self, order_item_id: int) -> Optional[OrderItem]:
        """Retrieve an order item by ID, or None if not found."""

    @abstractmethod
    def get_all_order_items(self) -> List[OrderItem]:
        """Retrieve all order items."""

    @abstractmethod
    def add_order_item(self, order_item_data: OrderItem) -> OrderItem:
        """Create a new order item record and return it with assigned ID."""

    @abstractmethod
    def update_order_item(self, order_item_data: OrderItem) -> OrderItem:
        """Update an existing order item record."""

    @abstractmethod
    def delete_order_item(self, order_item_id: int) -> bool:
        """Delete an order item record by ID; return True if deleted."""


class InMemoryOrderItemService(IOrderItemService):
    """Collection-based in-memory OrderItemService for Sprint 3 business logic."""

    def __init__(self, initial_items: Optional[List[OrderItem]] = None) -> None:
        self._storage: Dict[int, OrderItem] = {}
        self._next_id: int = 1
        if initial_items:
            for item in initial_items:
                self.add_order_item(item)

    def get_order_item_by_id(self, order_item_id: int) -> Optional[OrderItem]:
        return self._storage.get(order_item_id)

    def get_all_order_items(self) -> List[OrderItem]:
        return list(self._storage.values())

    def get_items_by_order_id(self, order_id: int) -> List[OrderItem]:
        """Return all order items belonging to a specific order."""
        return [item for item in self._storage.values() if item.order_id == order_id]

    def add_order_item(self, order_item_data: OrderItem) -> OrderItem:
        if order_item_data.quantity <= 0:
            raise ValueError("Order item quantity must be greater than zero.")
        if order_item_data.order_item_id is None:
            order_item_data.order_item_id = self._next_id
            self._next_id += 1
        else:
            self._next_id = max(self._next_id, order_item_data.order_item_id + 1)
        self._storage[order_item_data.order_item_id] = order_item_data
        return order_item_data

    def update_order_item(self, order_item_data: OrderItem) -> OrderItem:
        if (
            order_item_data.order_item_id is None
            or order_item_data.order_item_id not in self._storage
        ):
            raise ValueError(f"OrderItem ID {order_item_data.order_item_id} does not exist.")
        if order_item_data.quantity <= 0:
            raise ValueError("Order item quantity must be greater than zero.")
        self._storage[order_item_data.order_item_id] = order_item_data
        return order_item_data

    def delete_order_item(self, order_item_id: int) -> bool:
        return self._storage.pop(order_item_id, None) is not None


class OrderItemService(IOrderItemService):
    """SQL Server DAO implementation for OrderItem CRUD operations."""

    connection: Optional[Any] = None

    def __init__(
        self,
        db_context: Optional[DatabaseContext] = None,
        connection: Optional[Any] = None,
    ) -> None:
        if connection is not None:
            OrderItemService.connection = connection
            self._db = DatabaseContext(connection=connection)
        elif db_context is not None:
            OrderItemService.connection = db_context.connection
            self._db = db_context
        else:
            OrderItemService.connection = DBConnection.get_connection()
            self._db = DatabaseContext(connection=OrderItemService.connection)

    @staticmethod
    def _row_to_order_item(row: Any) -> OrderItem:
        menu_item = None
        if hasattr(row, "ItemName"):
            menu_item = MenuItem(
                item_id=int(row.ItemID),
                restaurant_id=int(row.RestaurantID) if hasattr(row, "RestaurantID") else None,
                item_name=row.ItemName,
                price=float(row.Price),
            )
        return OrderItem(
            order_item_id=int(row.OrderItemID),
            order_id=int(row.OrderID),
            item_id=int(row.ItemID),
            menu_item=menu_item,
            quantity=int(row.Quantity),
        )

    def get_order_item_by_id(self, order_item_id: int) -> Optional[OrderItem]:
        sql = (
            "SELECT oi.OrderItemID, oi.OrderID, oi.ItemID, oi.Quantity, "
            "mi.RestaurantID, mi.ItemName, mi.Price "
            "FROM dbo.OrderItem oi "
            "JOIN dbo.MenuItem mi ON oi.ItemID = mi.ItemID "
            "WHERE oi.OrderItemID = ?"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (order_item_id,))
                row = cursor.fetchone()
                return self._row_to_order_item(row) if row else None
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error fetching order item {order_item_id}: {exc}"
            ) from exc

    def get_all_order_items(self) -> List[OrderItem]:
        sql = (
            "SELECT oi.OrderItemID, oi.OrderID, oi.ItemID, oi.Quantity, "
            "mi.RestaurantID, mi.ItemName, mi.Price "
            "FROM dbo.OrderItem oi "
            "JOIN dbo.MenuItem mi ON oi.ItemID = mi.ItemID "
            "ORDER BY oi.OrderItemID"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql)
                return [self._row_to_order_item(row) for row in cursor.fetchall()]
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching order items: {exc}") from exc

    def get_items_by_order_id(self, order_id: int) -> List[OrderItem]:
        sql = (
            "SELECT oi.OrderItemID, oi.OrderID, oi.ItemID, oi.Quantity, "
            "mi.RestaurantID, mi.ItemName, mi.Price "
            "FROM dbo.OrderItem oi "
            "JOIN dbo.MenuItem mi ON oi.ItemID = mi.ItemID "
            "WHERE oi.OrderID = ? "
            "ORDER BY oi.OrderItemID"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (order_id,))
                return [self._row_to_order_item(row) for row in cursor.fetchall()]
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error fetching order items for order {order_id}: {exc}"
            ) from exc

    def add_order_item(self, order_item_data: OrderItem) -> OrderItem:
        if order_item_data.order_id is None or order_item_data.item_id is None:
            raise ValueError("OrderID and ItemID are required for an order item.")
        if order_item_data.quantity <= 0:
            raise ValueError("Order item quantity must be greater than zero.")

        sql = (
            "INSERT INTO dbo.OrderItem (OrderID, ItemID, Quantity) "
            "OUTPUT INSERTED.OrderItemID "
            "VALUES (?, ?, ?)"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        order_item_data.order_id,
                        order_item_data.item_id,
                        order_item_data.quantity,
                    ),
                )
                new_id = cursor.fetchone()[0]
                order_item_data.order_item_id = int(new_id)
                return order_item_data
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot add order item (invalid OrderID/ItemID or quantity): {exc}"
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error adding order item: {exc}") from exc

    def update_order_item(self, order_item_data: OrderItem) -> OrderItem:
        if order_item_data.order_item_id is None:
            raise ValueError("OrderItem ID is required for update.")
        if order_item_data.quantity <= 0:
            raise ValueError("Order item quantity must be greater than zero.")

        sql = (
            "UPDATE dbo.OrderItem "
            "SET OrderID = ?, ItemID = ?, Quantity = ? "
            "WHERE OrderItemID = ?"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        order_item_data.order_id,
                        order_item_data.item_id,
                        order_item_data.quantity,
                        order_item_data.order_item_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError(
                        f"OrderItem ID {order_item_data.order_item_id} was not found."
                    )
                return order_item_data
        except pyodbc.IntegrityError as exc:
            raise ValueError(f"Cannot update order item: {exc}") from exc
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error updating order item {order_item_data.order_item_id}: {exc}"
            ) from exc

    def delete_order_item(self, order_item_id: int) -> bool:
        sql = "DELETE FROM dbo.OrderItem WHERE OrderItemID = ?"
        try:
            with self._db.transaction() as cursor:
                cursor.execute(sql, (order_item_id,))
                return cursor.rowcount > 0
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error deleting order item {order_item_id}: {exc}"
            ) from exc
