"""MenuItem service contract and in-memory / SQL Server implementations."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pyodbc

from dao.database_context import DatabaseContext
from entity.menu_item import MenuItem, PriceType
from util.db_connection import DBConnection


class IMenuItemService(ABC):
    """Abstract service contract for MenuItem CRUD and pricing operations."""

    @abstractmethod
    def get_menu_item_by_id(self, menu_item_id: int) -> Optional[MenuItem]:
        """Retrieve a menu item by ID, or None if not found."""

    @abstractmethod
    def get_all_menu_items(self) -> List[MenuItem]:
        """Retrieve all menu items."""

    @abstractmethod
    def add_menu_item(self, menu_item_data: MenuItem) -> MenuItem:
        """Create a new menu item record and return it with assigned ID."""

    @abstractmethod
    def update_menu_item(self, menu_item_data: MenuItem) -> MenuItem:
        """Update an existing menu item record."""

    @abstractmethod
    def delete_menu_item(self, menu_item_id: int) -> bool:
        """Delete a menu item record by ID; return True if deleted."""


class InMemoryMenuItemService(IMenuItemService):
    """Collection-based in-memory MenuItemService for Sprint 3 business logic."""

    def __init__(self, initial_items: Optional[List[MenuItem]] = None) -> None:
        self._storage: Dict[int, MenuItem] = {}
        self._next_id: int = 1
        if initial_items:
            for item in initial_items:
                self.add_menu_item(item)

    def get_menu_item_by_id(self, menu_item_id: int) -> Optional[MenuItem]:
        return self._storage.get(menu_item_id)

    def get_all_menu_items(self) -> List[MenuItem]:
        return list(self._storage.values())

    def get_menu_items_by_restaurant(self, restaurant_id: int) -> List[MenuItem]:
        """Return all menu items belonging to a given restaurant."""
        return [item for item in self._storage.values() if item.restaurant_id == restaurant_id]

    def add_menu_item(self, menu_item_data: MenuItem) -> MenuItem:
        if not menu_item_data.item_name:
            raise ValueError("Menu item name must not be blank.")
        if menu_item_data.restaurant_id is None:
            raise ValueError("Menu item must belong to a valid restaurant_id.")
        if menu_item_data.item_id is None:
            menu_item_data.item_id = self._next_id
            self._next_id += 1
        else:
            self._next_id = max(self._next_id, menu_item_data.item_id + 1)
        self._storage[menu_item_data.item_id] = menu_item_data
        return menu_item_data

    def update_menu_item(self, menu_item_data: MenuItem) -> MenuItem:
        if menu_item_data.item_id is None or menu_item_data.item_id not in self._storage:
            raise ValueError(f"MenuItem ID {menu_item_data.item_id} does not exist.")
        if not menu_item_data.item_name:
            raise ValueError("Menu item name must not be blank.")
        self._storage[menu_item_data.item_id] = menu_item_data
        return menu_item_data

    def delete_menu_item(self, menu_item_id: int) -> bool:
        return self._storage.pop(menu_item_id, None) is not None

    def update_price(self, menu_item_id: int, new_price: PriceType) -> MenuItem:
        """Domain operation: update a menu item's price with validation."""
        item = self.get_menu_item_by_id(menu_item_id)
        if item is None:
            raise ValueError(f"MenuItem ID {menu_item_id} does not exist.")
        item.update_price(new_price)
        return item


class MenuItemService(IMenuItemService):
    """SQL Server DAO implementation for MenuItem CRUD and pricing operations."""

    connection: Optional[Any] = None

    def __init__(
        self,
        db_context: Optional[DatabaseContext] = None,
        connection: Optional[Any] = None,
    ) -> None:
        if connection is not None:
            MenuItemService.connection = connection
            self._db = DatabaseContext(connection=connection)
        elif db_context is not None:
            MenuItemService.connection = db_context.connection
            self._db = db_context
        else:
            MenuItemService.connection = DBConnection.get_connection()
            self._db = DatabaseContext(connection=MenuItemService.connection)

    @staticmethod
    def _row_to_menu_item(row: Any) -> MenuItem:
        return MenuItem(
            item_id=int(row.ItemID),
            restaurant_id=int(row.RestaurantID),
            item_name=row.ItemName,
            price=float(row.Price),
        )

    def get_menu_item_by_id(self, menu_item_id: int) -> Optional[MenuItem]:
        sql = "SELECT ItemID, RestaurantID, ItemName, Price FROM dbo.MenuItem WHERE ItemID = ?"
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (menu_item_id,))
                row = cursor.fetchone()
                return self._row_to_menu_item(row) if row else None
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching menu item {menu_item_id}: {exc}") from exc

    def get_all_menu_items(self) -> List[MenuItem]:
        sql = "SELECT ItemID, RestaurantID, ItemName, Price FROM dbo.MenuItem ORDER BY ItemID"
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql)
                return [self._row_to_menu_item(row) for row in cursor.fetchall()]
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching menu items: {exc}") from exc

    def get_menu_items_by_restaurant(self, restaurant_id: int) -> List[MenuItem]:
        sql = (
            "SELECT ItemID, RestaurantID, ItemName, Price "
            "FROM dbo.MenuItem WHERE RestaurantID = ? ORDER BY ItemID"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (restaurant_id,))
                return [self._row_to_menu_item(row) for row in cursor.fetchall()]
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error fetching menu items for restaurant {restaurant_id}: {exc}"
            ) from exc

    def add_menu_item(self, menu_item_data: MenuItem) -> MenuItem:
        if not menu_item_data.item_name:
            raise ValueError("Menu item name must not be blank.")
        if menu_item_data.restaurant_id is None:
            raise ValueError("Restaurant ID is required for a menu item.")

        sql = (
            "INSERT INTO dbo.MenuItem (RestaurantID, ItemName, Price) "
            "OUTPUT INSERTED.ItemID "
            "VALUES (?, ?, ?)"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        menu_item_data.restaurant_id,
                        menu_item_data.item_name,
                        menu_item_data.price,
                    ),
                )
                new_id = cursor.fetchone()[0]
                menu_item_data.item_id = int(new_id)
                return menu_item_data
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot add menu item (invalid RestaurantID={menu_item_data.restaurant_id} or price): {exc}"
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error adding menu item: {exc}") from exc

    def update_menu_item(self, menu_item_data: MenuItem) -> MenuItem:
        if menu_item_data.item_id is None:
            raise ValueError("MenuItem ID is required for update.")
        if not menu_item_data.item_name:
            raise ValueError("Menu item name must not be blank.")
        sql = (
            "UPDATE dbo.MenuItem "
            "SET RestaurantID = ?, ItemName = ?, Price = ? "
            "WHERE ItemID = ?"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        menu_item_data.restaurant_id,
                        menu_item_data.item_name,
                        menu_item_data.price,
                        menu_item_data.item_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError(f"MenuItem ID {menu_item_data.item_id} was not found.")
                return menu_item_data
        except pyodbc.IntegrityError as exc:
            raise ValueError(f"Cannot update menu item: {exc}") from exc
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error updating menu item {menu_item_data.item_id}: {exc}"
            ) from exc

    def update_price(self, menu_item_id: int, new_price: PriceType) -> MenuItem:
        """Domain operation: validate and update a menu item's price in SQL Server."""
        item = self.get_menu_item_by_id(menu_item_id)
        if item is None:
            raise ValueError(f"MenuItem ID {menu_item_id} does not exist.")
        item.update_price(new_price)
        return self.update_menu_item(item)

    def delete_menu_item(self, menu_item_id: int) -> bool:
        sql = "DELETE FROM dbo.MenuItem WHERE ItemID = ?"
        try:
            with self._db.transaction() as cursor:
                cursor.execute(sql, (menu_item_id,))
                return cursor.rowcount > 0
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot delete MenuItem ID {menu_item_id} because order items reference it."
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error deleting menu item {menu_item_id}: {exc}") from exc
