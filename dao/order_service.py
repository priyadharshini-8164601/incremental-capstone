"""Order service contract and in-memory / SQL Server implementations."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional

import pyodbc

from dao.database_context import DatabaseContext
from dao.menu_item_service import IMenuItemService
from dao.order_item_service import IOrderItemService
from dao.payment_service import PaymentService
from dao.restaurant_service import IRestaurantService
from dao.rider_service import IRiderService
from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider
from exception.custom_exceptions import (
    EmptyOrderError,
    InvalidMenuItemError,
    OrderNotFoundError,
    PaymentDeclinedError,
    RestaurantAtCapacityError,
    RiderUnavailableError,
)
from util.db_connection import DBConnection


class IOrderService(ABC):
    """Abstract service contract for Order CRUD and order workflow operations."""

    @abstractmethod
    def get_order_by_id(self, order_id: int) -> Order:
        """Retrieve an order by ID or raise OrderNotFoundError."""

    @abstractmethod
    def get_all_orders(self) -> List[Order]:
        """Retrieve all orders."""

    @abstractmethod
    def add_order(self, order_data: Order) -> Order:
        """Create a new order record and return it with assigned ID."""

    @abstractmethod
    def update_order(self, order_data: Order) -> Order:
        """Update an existing order record."""

    @abstractmethod
    def delete_order(self, order_id: int) -> bool:
        """Delete an order record by ID; return True if deleted."""


class InMemoryOrderService(IOrderService):
    """Collection-based in-memory OrderService enforcing Sprint 3 domain rules."""

    def __init__(
        self,
        restaurant_service: Optional[IRestaurantService] = None,
        menu_item_service: Optional[IMenuItemService] = None,
        rider_service: Optional[IRiderService] = None,
        order_item_service: Optional[IOrderItemService] = None,
        payment_service: Optional[PaymentService] = None,
        initial_orders: Optional[List[Order]] = None,
    ) -> None:
        self._storage: Dict[int, Order] = {}
        self._next_id: int = 1
        self._restaurant_service = restaurant_service
        self._menu_item_service = menu_item_service
        self._rider_service = rider_service
        self._order_item_service = order_item_service
        self._payment_service = payment_service or PaymentService()

        if initial_orders:
            for order in initial_orders:
                self._storage[order.order_id or self._next_id] = order
                if order.order_id is not None:
                    self._next_id = max(self._next_id, order.order_id + 1)
                else:
                    order.order_id = self._next_id
                    self._next_id += 1

    def get_order_by_id(self, order_id: int) -> Order:
        order = self._storage.get(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order with ID {order_id} was not found.")
        return order

    def get_all_orders(self) -> List[Order]:
        return list(self._storage.values())

    def add_order(self, order_data: Order) -> Order:
        if not order_data.items:
            raise EmptyOrderError("An order must contain at least one item.")
        order_data.calculate_total()
        if order_data.order_id is None:
            order_data.order_id = self._next_id
            self._next_id += 1
        else:
            self._next_id = max(self._next_id, order_data.order_id + 1)
        self._storage[order_data.order_id] = order_data
        if self._order_item_service is not None:
            for item in order_data.items:
                item.order_id = order_data.order_id
                self._order_item_service.add_order_item(item)
        return order_data

    def place_order(
        self,
        order_data: Order,
        payment_authorized: bool = True,
        card_last4: str = "4242",
    ) -> Order:
        """Full domain workflow: validate items, ownership, capacity, payment, and persist."""
        if not order_data.items:
            raise EmptyOrderError("An order must contain at least one item.")

        restaurant = order_data.restaurant
        if restaurant is None and self._restaurant_service is not None and order_data.restaurant_id:
            restaurant = self._restaurant_service.get_restaurant_by_id(order_data.restaurant_id)
            order_data.restaurant = restaurant

        if restaurant is not None:
            # Verify menu item ownership against restaurant
            for order_item in order_data.items:
                menu_item = order_item.menu_item
                if menu_item is None and self._menu_item_service is not None and order_item.item_id:
                    menu_item = self._menu_item_service.get_menu_item_by_id(order_item.item_id)
                    order_item.menu_item = menu_item
                if menu_item is None:
                    raise InvalidMenuItemError(
                        f"Menu item ID {order_item.item_id} does not exist."
                    )
                if (
                    restaurant.restaurant_id is not None
                    and menu_item.restaurant_id is not None
                    and menu_item.restaurant_id != restaurant.restaurant_id
                ):
                    raise InvalidMenuItemError(
                        f"Menu item '{menu_item.item_name}' belongs to restaurant "
                        f"#{menu_item.restaurant_id}, not #{restaurant.restaurant_id}."
                    )
            restaurant.accept_order(order_data)

        total = order_data.calculate_total()

        try:
            self._payment_service.charge(
                order=order_data,
                amount=total,
                payment_authorized=payment_authorized,
                card_last4=card_last4,
            )
        except PaymentDeclinedError:
            order_data.status = "PendingPayment"
            raise

        if order_data.rider is not None:
            order_data.assign_rider(order_data.rider)
        elif order_data.rider_id is not None and self._rider_service is not None:
            rider = self._rider_service.get_rider_by_id(order_data.rider_id)
            if rider is not None:
                order_data.assign_rider(rider)

        return self.add_order(order_data)

    def update_order(self, order_data: Order) -> Order:
        if order_data.order_id is None or order_data.order_id not in self._storage:
            raise OrderNotFoundError(f"Order with ID {order_data.order_id} was not found.")
        if order_data.items:
            order_data.calculate_total()
        self._storage[order_data.order_id] = order_data
        return order_data

    def delete_order(self, order_id: int) -> bool:
        if order_id not in self._storage:
            raise OrderNotFoundError(f"Order with ID {order_id} was not found.")
        self._storage.pop(order_id)
        return True

    def assign_rider(self, order_id: int, rider_id: int) -> Order:
        """Assign an available rider to an existing order."""
        order = self.get_order_by_id(order_id)
        if self._rider_service is None:
            raise ValueError("RiderService is required to look up rider by ID.")
        rider = self._rider_service.get_rider_by_id(rider_id)
        if rider is None:
            raise ValueError(f"Rider ID {rider_id} does not exist.")
        order.assign_rider(rider)
        return order

    def mark_delivered(self, order_id: int) -> Order:
        """Mark an existing order as delivered."""
        order = self.get_order_by_id(order_id)
        order.mark_delivered()
        return order


class OrderService(IOrderService):
    """SQL Server DAO implementation for Order CRUD and multi-table transactions."""

    connection: Optional[Any] = None

    def __init__(
        self,
        db_context: Optional[DatabaseContext] = None,
        connection: Optional[Any] = None,
        payment_service: Optional[PaymentService] = None,
    ) -> None:
        if connection is not None:
            OrderService.connection = connection
            self._db = DatabaseContext(connection=connection)
        elif db_context is not None:
            OrderService.connection = db_context.connection
            self._db = db_context
        else:
            OrderService.connection = DBConnection.get_connection()
            self._db = DatabaseContext(connection=OrderService.connection)
        self._payment_service = payment_service or PaymentService()

    @staticmethod
    def _row_to_order(row: Any, items: Optional[List[OrderItem]] = None) -> Order:
        customer = Customer(
            customer_id=int(row.CustomerID),
            first_name=row.CustFirstName,
            last_name=row.CustLastName,
            phone=row.CustPhone if row.CustPhone else None,
            address=row.CustAddress or "",
        )
        restaurant = Restaurant(
            restaurant_id=int(row.RestaurantID),
            name=row.RestName,
            cuisine=row.RestCuisine or "",
            city=row.RestCity or "",
            capacity_per_hour=int(row.CapacityPerHour) if row.CapacityPerHour is not None else 0,
        )
        rider = Rider(
            rider_id=int(row.RiderID),
            first_name=row.RiderFirstName,
            last_name=row.RiderLastName,
            phone=None,
            vehicle_type=row.RiderVehicleType or "",
            status=row.RiderStatus or "Offline",
        )
        return Order(
            order_id=int(row.OrderID),
            customer=customer,
            restaurant=restaurant,
            rider=rider,
            items=items if items is not None else [],
            order_date=row.OrderDate,
            status=row.Status,
            total_amount=float(row.TotalAmount),
            allow_empty=True,
        )

    def _fetch_items_for_orders(self, cursor: Any, order_id: Optional[int] = None) -> Dict[int, List[OrderItem]]:
        sql = (
            "SELECT oi.OrderItemID, oi.OrderID, oi.ItemID, oi.Quantity, "
            "mi.RestaurantID, mi.ItemName, mi.Price "
            "FROM dbo.OrderItem oi "
            "JOIN dbo.MenuItem mi ON oi.ItemID = mi.ItemID "
        )
        params: tuple[Any, ...] = ()
        if order_id is not None:
            sql += "WHERE oi.OrderID = ? "
            params = (order_id,)
        sql += "ORDER BY oi.OrderItemID"

        cursor.execute(sql, params)
        grouped: Dict[int, List[OrderItem]] = {}
        for row in cursor.fetchall():
            menu_item = MenuItem(
                item_id=int(row.ItemID),
                restaurant_id=int(row.RestaurantID),
                item_name=row.ItemName,
                price=float(row.Price),
            )
            oi = OrderItem(
                order_item_id=int(row.OrderItemID),
                order_id=int(row.OrderID),
                menu_item=menu_item,
                quantity=int(row.Quantity),
            )
            grouped.setdefault(int(row.OrderID), []).append(oi)
        return grouped

    def get_order_by_id(self, order_id: int) -> Order:
        sql = (
            "SELECT o.OrderID, o.CustomerID, o.RestaurantID, o.RiderID, "
            "o.OrderDate, o.Status, o.TotalAmount, "
            "c.FirstName AS CustFirstName, c.LastName AS CustLastName, "
            "c.Phone AS CustPhone, c.Address AS CustAddress, "
            "r.Name AS RestName, r.Cuisine AS RestCuisine, r.City AS RestCity, "
            "r.CapacityPerHour, "
            "rd.FirstName AS RiderFirstName, rd.LastName AS RiderLastName, "
            "rd.VehicleType AS RiderVehicleType, rd.Status AS RiderStatus "
            "FROM dbo.[Order] o "
            "JOIN dbo.Customer c ON o.CustomerID = c.CustomerID "
            "JOIN dbo.Restaurant r ON o.RestaurantID = r.RestaurantID "
            "JOIN dbo.Rider rd ON o.RiderID = rd.RiderID "
            "WHERE o.OrderID = ?"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (order_id,))
                row = cursor.fetchone()
                if row is None:
                    raise OrderNotFoundError(f"Order with ID {order_id} was not found.")
                items_map = self._fetch_items_for_orders(cursor, order_id=order_id)
                return self._row_to_order(row, items=items_map.get(order_id, []))
        except OrderNotFoundError:
            raise
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching order {order_id}: {exc}") from exc

    def get_all_orders(self) -> List[Order]:
        sql = (
            "SELECT o.OrderID, o.CustomerID, o.RestaurantID, o.RiderID, "
            "o.OrderDate, o.Status, o.TotalAmount, "
            "c.FirstName AS CustFirstName, c.LastName AS CustLastName, "
            "c.Phone AS CustPhone, c.Address AS CustAddress, "
            "r.Name AS RestName, r.Cuisine AS RestCuisine, r.City AS RestCity, "
            "r.CapacityPerHour, "
            "rd.FirstName AS RiderFirstName, rd.LastName AS RiderLastName, "
            "rd.VehicleType AS RiderVehicleType, rd.Status AS RiderStatus "
            "FROM dbo.[Order] o "
            "JOIN dbo.Customer c ON o.CustomerID = c.CustomerID "
            "JOIN dbo.Restaurant r ON o.RestaurantID = r.RestaurantID "
            "JOIN dbo.Rider rd ON o.RiderID = rd.RiderID "
            "ORDER BY o.OrderID"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql)
                rows = cursor.fetchall()
                items_map = self._fetch_items_for_orders(cursor)
                return [
                    self._row_to_order(row, items=items_map.get(int(row.OrderID), []))
                    for row in rows
                ]
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching orders: {exc}") from exc

    def add_order(self, order_data: Order) -> Order:
        """Insert an Order and its OrderItems in a single SQL Server transaction."""
        if not order_data.items:
            raise EmptyOrderError("An order must contain at least one item.")
        if order_data.customer_id is None or order_data.restaurant_id is None or order_data.rider_id is None:
            raise ValueError("CustomerID, RestaurantID, and RiderID are required by dbo.[Order].")

        order_sql = (
            "INSERT INTO dbo.[Order] "
            "(CustomerID, RestaurantID, RiderID, OrderDate, Status, TotalAmount) "
            "OUTPUT INSERTED.OrderID "
            "VALUES (?, ?, ?, ?, ?, ?)"
        )
        item_sql = (
            "INSERT INTO dbo.OrderItem (OrderID, ItemID, Quantity) "
            "OUTPUT INSERTED.OrderItemID "
            "VALUES (?, ?, ?)"
        )

        try:
            with self._db.transaction() as cursor:
                # 1. Validate restaurant capacity from live active orders
                cursor.execute(
                    "SELECT Name, CapacityPerHour FROM dbo.Restaurant WHERE RestaurantID = ?",
                    (order_data.restaurant_id,),
                )
                rest_row = cursor.fetchone()
                if rest_row is None:
                    raise ValueError(f"Restaurant ID {order_data.restaurant_id} does not exist.")
                capacity = int(rest_row.CapacityPerHour or 0)
                cursor.execute(
                    "SELECT COUNT(*) FROM dbo.[Order] "
                    "WHERE RestaurantID = ? AND UPPER(Status) IN ('PLACED', 'PREPARING')",
                    (order_data.restaurant_id,),
                )
                active_queue = int(cursor.fetchone()[0])
                if active_queue >= capacity:
                    raise RestaurantAtCapacityError(
                        f"Restaurant '{rest_row.Name}' is at capacity ({active_queue}/{capacity})."
                    )

                # 2. Validate rider availability
                cursor.execute(
                    "SELECT FirstName, LastName, Status FROM dbo.Rider WHERE RiderID = ?",
                    (order_data.rider_id,),
                )
                rider_row = cursor.fetchone()
                if rider_row is None:
                    raise ValueError(f"Rider ID {order_data.rider_id} does not exist.")
                if str(rider_row.Status).strip().upper() != "AVAILABLE":
                    raise RiderUnavailableError(
                        f"Rider {rider_row.FirstName} {rider_row.LastName} "
                        f"(ID={order_data.rider_id}) is {rider_row.Status} and unavailable."
                    )

                # 3. Validate menu items exist and belong to the selected restaurant
                computed_total = 0.0
                for oi in order_data.items:
                    if oi.item_id is None:
                        raise InvalidMenuItemError("Order item is missing a valid ItemID.")
                    cursor.execute(
                        "SELECT ItemID, RestaurantID, ItemName, Price "
                        "FROM dbo.MenuItem WHERE ItemID = ?",
                        (oi.item_id,),
                    )
                    mi_row = cursor.fetchone()
                    if mi_row is None:
                        raise InvalidMenuItemError(f"MenuItem ID {oi.item_id} does not exist.")
                    if int(mi_row.RestaurantID) != int(order_data.restaurant_id):
                        raise InvalidMenuItemError(
                            f"Menu item '{mi_row.ItemName}' belongs to Restaurant #{mi_row.RestaurantID}, "
                            f"not Restaurant #{order_data.restaurant_id}."
                        )
                    oi.menu_item = MenuItem(
                        item_id=int(mi_row.ItemID),
                        restaurant_id=int(mi_row.RestaurantID),
                        item_name=mi_row.ItemName,
                        price=float(mi_row.Price),
                    )
                    computed_total += oi.subtotal()

                order_data.total_amount = round(computed_total, 2)
                order_dt = order_data.order_date or datetime.now()

                # 4. Insert Order row
                cursor.execute(
                    order_sql,
                    (
                        order_data.customer_id,
                        order_data.restaurant_id,
                        order_data.rider_id,
                        order_dt,
                        order_data.status or "Placed",
                        order_data.total_amount,
                    ),
                )
                new_order_id = int(cursor.fetchone()[0])
                order_data.order_id = new_order_id

                # 5. Insert OrderItem rows
                for oi in order_data.items:
                    oi.order_id = new_order_id
                    cursor.execute(item_sql, (new_order_id, oi.item_id, oi.quantity))
                    oi.order_item_id = int(cursor.fetchone()[0])

                # 6. Mark assigned rider Busy if order is active
                if (order_data.status or "Placed").strip().upper() in {"PLACED", "PREPARING"}:
                    cursor.execute(
                        "UPDATE dbo.Rider SET Status = 'Busy' WHERE RiderID = ?",
                        (order_data.rider_id,),
                    )

                return order_data
        except (
            EmptyOrderError,
            RestaurantAtCapacityError,
            RiderUnavailableError,
            InvalidMenuItemError,
            ValueError,
        ):
            raise
        except pyodbc.IntegrityError as exc:
            raise ValueError(f"Cannot place order due to integrity constraint: {exc}") from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error adding order: {exc}") from exc

    def place_order(
        self,
        order_data: Order,
        payment_authorized: bool = True,
        card_last4: str = "4242",
    ) -> Order:
        """Authorize payment and persist the order atomically."""
        if not order_data.items:
            raise EmptyOrderError("An order must contain at least one item.")
        total = order_data.calculate_total()
        self._payment_service.charge(
            order=order_data,
            amount=total,
            payment_authorized=payment_authorized,
            card_last4=card_last4,
        )
        return self.add_order(order_data)

    def update_order(self, order_data: Order) -> Order:
        if order_data.order_id is None:
            raise ValueError("Order ID is required for update.")
        sql = (
            "UPDATE dbo.[Order] "
            "SET CustomerID = ?, RestaurantID = ?, RiderID = ?, "
            "OrderDate = ?, Status = ?, TotalAmount = ? "
            "WHERE OrderID = ?"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        order_data.customer_id,
                        order_data.restaurant_id,
                        order_data.rider_id,
                        order_data.order_date,
                        order_data.status,
                        order_data.total_amount,
                        order_data.order_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise OrderNotFoundError(
                        f"Order with ID {order_data.order_id} was not found."
                    )
                return order_data
        except OrderNotFoundError:
            raise
        except pyodbc.IntegrityError as exc:
            raise ValueError(f"Cannot update order {order_data.order_id}: {exc}") from exc
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error updating order {order_data.order_id}: {exc}"
            ) from exc

    def delete_order(self, order_id: int) -> bool:
        """Delete an order and its child order items inside a single transaction."""
        try:
            with self._db.transaction() as cursor:
                cursor.execute("SELECT 1 FROM dbo.[Order] WHERE OrderID = ?", (order_id,))
                if cursor.fetchone() is None:
                    raise OrderNotFoundError(f"Order with ID {order_id} was not found.")
                cursor.execute("DELETE FROM dbo.OrderItem WHERE OrderID = ?", (order_id,))
                cursor.execute("DELETE FROM dbo.[Order] WHERE OrderID = ?", (order_id,))
                return cursor.rowcount > 0
        except OrderNotFoundError:
            raise
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error deleting order {order_id}: {exc}") from exc

    def assign_rider(self, order_id: int, rider_id: int) -> Order:
        """Assign an available rider to an existing order in SQL Server."""
        try:
            with self._db.transaction() as cursor:
                cursor.execute("SELECT OrderID FROM dbo.[Order] WHERE OrderID = ?", (order_id,))
                if cursor.fetchone() is None:
                    raise OrderNotFoundError(f"Order with ID {order_id} was not found.")

                cursor.execute(
                    "SELECT FirstName, LastName, Status FROM dbo.Rider WHERE RiderID = ?",
                    (rider_id,),
                )
                rider_row = cursor.fetchone()
                if rider_row is None:
                    raise ValueError(f"Rider ID {rider_id} does not exist.")
                if str(rider_row.Status).strip().upper() != "AVAILABLE":
                    raise RiderUnavailableError(
                        f"Rider {rider_row.FirstName} {rider_row.LastName} "
                        f"is {rider_row.Status} and cannot accept another order."
                    )

                cursor.execute(
                    "UPDATE dbo.[Order] SET RiderID = ? WHERE OrderID = ?",
                    (rider_id, order_id),
                )
                cursor.execute(
                    "UPDATE dbo.Rider SET Status = 'Busy' WHERE RiderID = ?",
                    (rider_id,),
                )
            return self.get_order_by_id(order_id)
        except (OrderNotFoundError, RiderUnavailableError, ValueError):
            raise
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error assigning rider {rider_id} to order {order_id}: {exc}"
            ) from exc

    def mark_delivered(self, order_id: int) -> Order:
        """Mark an order Delivered and free its assigned rider in a transaction."""
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    "SELECT RiderID FROM dbo.[Order] WHERE OrderID = ?",
                    (order_id,),
                )
                row = cursor.fetchone()
                if row is None:
                    raise OrderNotFoundError(f"Order with ID {order_id} was not found.")
                rider_id = int(row.RiderID)
                cursor.execute(
                    "UPDATE dbo.[Order] SET Status = 'Delivered' WHERE OrderID = ?",
                    (order_id,),
                )
                cursor.execute(
                    "UPDATE dbo.Rider SET Status = 'Available' WHERE RiderID = ?",
                    (rider_id,),
                )
            updated = self.get_order_by_id(order_id)
            updated.delivered_at = datetime.now()
            return updated
        except OrderNotFoundError:
            raise
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error marking order {order_id} delivered: {exc}"
            ) from exc
