"""Restaurant service contract and in-memory / SQL Server implementations."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pyodbc

from dao.database_context import DatabaseContext
from entity.order import Order
from entity.restaurant import Restaurant
from util.db_connection import DBConnection


class IRestaurantService(ABC):
    """Abstract service contract for Restaurant CRUD and capacity operations."""

    @abstractmethod
    def get_restaurant_by_id(self, restaurant_id: int) -> Optional[Restaurant]:
        """Retrieve a restaurant by ID, or None if not found."""

    @abstractmethod
    def get_all_restaurants(self) -> List[Restaurant]:
        """Retrieve all restaurants."""

    @abstractmethod
    def add_restaurant(self, restaurant_data: Restaurant) -> Restaurant:
        """Create a new restaurant record and return it with assigned ID."""

    @abstractmethod
    def update_restaurant(self, restaurant_data: Restaurant) -> Restaurant:
        """Update an existing restaurant record."""

    @abstractmethod
    def delete_restaurant(self, restaurant_id: int) -> bool:
        """Delete a restaurant record by ID; return True if deleted."""


class InMemoryRestaurantService(IRestaurantService):
    """Collection-based in-memory RestaurantService for Sprint 3 business logic."""

    def __init__(self, initial_restaurants: Optional[List[Restaurant]] = None) -> None:
        self._storage: Dict[int, Restaurant] = {}
        self._next_id: int = 1
        if initial_restaurants:
            for restaurant in initial_restaurants:
                self.add_restaurant(restaurant)

    def get_restaurant_by_id(self, restaurant_id: int) -> Optional[Restaurant]:
        return self._storage.get(restaurant_id)

    def get_all_restaurants(self) -> List[Restaurant]:
        return list(self._storage.values())

    def add_restaurant(self, restaurant_data: Restaurant) -> Restaurant:
        if not restaurant_data.name:
            raise ValueError("Restaurant name must not be blank.")
        if restaurant_data.restaurant_id is None:
            restaurant_data.restaurant_id = self._next_id
            self._next_id += 1
        else:
            self._next_id = max(self._next_id, restaurant_data.restaurant_id + 1)
        self._storage[restaurant_data.restaurant_id] = restaurant_data
        return restaurant_data

    def update_restaurant(self, restaurant_data: Restaurant) -> Restaurant:
        if restaurant_data.restaurant_id is None or restaurant_data.restaurant_id not in self._storage:
            raise ValueError(f"Restaurant ID {restaurant_data.restaurant_id} does not exist.")
        if not restaurant_data.name:
            raise ValueError("Restaurant name must not be blank.")
        self._storage[restaurant_data.restaurant_id] = restaurant_data
        return restaurant_data

    def delete_restaurant(self, restaurant_id: int) -> bool:
        return self._storage.pop(restaurant_id, None) is not None

    def is_restaurant_at_capacity(self, restaurant_id: int) -> bool:
        """Domain operation: check whether restaurant queue reached capacity."""
        restaurant = self.get_restaurant_by_id(restaurant_id)
        if restaurant is None:
            raise ValueError(f"Restaurant ID {restaurant_id} does not exist.")
        return restaurant.is_at_capacity()

    def accept_order(self, restaurant_id: int, order: Order) -> Restaurant:
        """Domain operation: accept an order after verifying capacity and menu items."""
        restaurant = self.get_restaurant_by_id(restaurant_id)
        if restaurant is None:
            raise ValueError(f"Restaurant ID {restaurant_id} does not exist.")
        restaurant.accept_order(order)
        return restaurant


class RestaurantService(IRestaurantService):
    """SQL Server DAO implementation for Restaurant CRUD and capacity operations."""

    connection: Optional[Any] = None

    def __init__(
        self,
        db_context: Optional[DatabaseContext] = None,
        connection: Optional[Any] = None,
    ) -> None:
        if connection is not None:
            RestaurantService.connection = connection
            self._db = DatabaseContext(connection=connection)
        elif db_context is not None:
            RestaurantService.connection = db_context.connection
            self._db = db_context
        else:
            RestaurantService.connection = DBConnection.get_connection()
            self._db = DatabaseContext(connection=RestaurantService.connection)

    @staticmethod
    def _row_to_restaurant(row: Any, active_queue: int = 0) -> Restaurant:
        capacity = int(row.CapacityPerHour) if row.CapacityPerHour is not None else 0
        # Avoid capping hydration if historical DB rows exceed capacity
        safe_queue = min(active_queue, capacity) if capacity >= 0 else 0
        restaurant = Restaurant(
            restaurant_id=int(row.RestaurantID),
            name=row.Name,
            cuisine=row.Cuisine or "",
            city=row.City or "",
            capacity_per_hour=capacity,
            current_queue_size=safe_queue,
        )
        return restaurant

    def _get_active_queue_count(self, cursor: Any, restaurant_id: int) -> int:
        cursor.execute(
            "SELECT COUNT(*) FROM dbo.[Order] "
            "WHERE RestaurantID = ? AND UPPER(Status) IN ('PLACED', 'PREPARING')",
            (restaurant_id,),
        )
        row = cursor.fetchone()
        return int(row[0]) if row else 0

    def get_restaurant_by_id(self, restaurant_id: int) -> Optional[Restaurant]:
        sql = (
            "SELECT RestaurantID, Name, Cuisine, City, CapacityPerHour "
            "FROM dbo.Restaurant WHERE RestaurantID = ?"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (restaurant_id,))
                row = cursor.fetchone()
                if not row:
                    return None
                queue_size = self._get_active_queue_count(cursor, restaurant_id)
                return self._row_to_restaurant(row, active_queue=queue_size)
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching restaurant {restaurant_id}: {exc}") from exc

    def get_all_restaurants(self) -> List[Restaurant]:
        sql = (
            "SELECT r.RestaurantID, r.Name, r.Cuisine, r.City, r.CapacityPerHour, "
            "COALESCE(q.ActiveQueue, 0) AS ActiveQueue "
            "FROM dbo.Restaurant r "
            "LEFT JOIN ("
            "  SELECT RestaurantID, COUNT(*) AS ActiveQueue "
            "  FROM dbo.[Order] "
            "  WHERE UPPER(Status) IN ('PLACED', 'PREPARING') "
            "  GROUP BY RestaurantID"
            ") q ON r.RestaurantID = q.RestaurantID "
            "ORDER BY r.RestaurantID"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql)
                return [
                    self._row_to_restaurant(row, active_queue=int(row.ActiveQueue))
                    for row in cursor.fetchall()
                ]
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching restaurants: {exc}") from exc

    def add_restaurant(self, restaurant_data: Restaurant) -> Restaurant:
        if not restaurant_data.name:
            raise ValueError("Restaurant name must not be blank.")
        sql = (
            "INSERT INTO dbo.Restaurant (Name, Cuisine, City, CapacityPerHour) "
            "OUTPUT INSERTED.RestaurantID "
            "VALUES (?, ?, ?, ?)"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        restaurant_data.name,
                        restaurant_data.cuisine or None,
                        restaurant_data.city or None,
                        restaurant_data.capacity_per_hour,
                    ),
                )
                new_id = cursor.fetchone()[0]
                restaurant_data.restaurant_id = int(new_id)
                return restaurant_data
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error adding restaurant: {exc}") from exc

    def update_restaurant(self, restaurant_data: Restaurant) -> Restaurant:
        if restaurant_data.restaurant_id is None:
            raise ValueError("Restaurant ID is required for update.")
        if not restaurant_data.name:
            raise ValueError("Restaurant name must not be blank.")
        sql = (
            "UPDATE dbo.Restaurant "
            "SET Name = ?, Cuisine = ?, City = ?, CapacityPerHour = ? "
            "WHERE RestaurantID = ?"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        restaurant_data.name,
                        restaurant_data.cuisine or None,
                        restaurant_data.city or None,
                        restaurant_data.capacity_per_hour,
                        restaurant_data.restaurant_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError(f"Restaurant ID {restaurant_data.restaurant_id} was not found.")
                return restaurant_data
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error updating restaurant {restaurant_data.restaurant_id}: {exc}"
            ) from exc

    def delete_restaurant(self, restaurant_id: int) -> bool:
        sql = "DELETE FROM dbo.Restaurant WHERE RestaurantID = ?"
        try:
            with self._db.transaction() as cursor:
                cursor.execute(sql, (restaurant_id,))
                return cursor.rowcount > 0
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot delete Restaurant ID {restaurant_id} because menu items or orders reference it."
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error deleting restaurant {restaurant_id}: {exc}") from exc
