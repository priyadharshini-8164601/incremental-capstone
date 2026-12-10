"""Customer service contract and in-memory / SQL Server implementations."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pyodbc

from dao.database_context import DatabaseContext
from entity.customer import Customer
from entity.order import Order
from util.db_connection import DBConnection


class ICustomerService(ABC):
    """Abstract service contract for Customer CRUD and domain operations."""

    @abstractmethod
    def get_customer_by_id(self, customer_id: int) -> Optional[Customer]:
        """Retrieve a customer by ID, or None if not found."""

    @abstractmethod
    def get_all_customers(self) -> List[Customer]:
        """Retrieve all customers."""

    @abstractmethod
    def add_customer(self, customer_data: Customer) -> Customer:
        """Create a new customer record and return it with assigned ID."""

    @abstractmethod
    def update_customer(self, customer_data: Customer) -> Customer:
        """Update an existing customer record."""

    @abstractmethod
    def delete_customer(self, customer_id: int) -> bool:
        """Delete a customer record by ID; return True if deleted."""


class InMemoryCustomerService(ICustomerService):
    """Collection-based in-memory CustomerService for Sprint 3 business logic."""

    def __init__(self, initial_customers: Optional[List[Customer]] = None) -> None:
        self._storage: Dict[int, Customer] = {}
        self._next_id: int = 1
        if initial_customers:
            for customer in initial_customers:
                self.add_customer(customer)

    def get_customer_by_id(self, customer_id: int) -> Optional[Customer]:
        return self._storage.get(customer_id)

    def get_all_customers(self) -> List[Customer]:
        return list(self._storage.values())

    def add_customer(self, customer_data: Customer) -> Customer:
        if not customer_data.first_name or not customer_data.last_name:
            raise ValueError("Customer first name and last name must not be blank.")
        if not customer_data.phone:
            raise ValueError("Customer phone must not be blank.")
        for existing in self._storage.values():
            if existing.phone == customer_data.phone and existing.customer_id != customer_data.customer_id:
                raise ValueError(f"Phone number '{customer_data.phone}' is already registered.")
        if customer_data.customer_id is None:
            customer_data.customer_id = self._next_id
            self._next_id += 1
        else:
            self._next_id = max(self._next_id, customer_data.customer_id + 1)
        self._storage[customer_data.customer_id] = customer_data
        return customer_data

    def update_customer(self, customer_data: Customer) -> Customer:
        if customer_data.customer_id is None or customer_data.customer_id not in self._storage:
            raise ValueError(f"Customer ID {customer_data.customer_id} does not exist.")
        if not customer_data.first_name or not customer_data.last_name:
            raise ValueError("Customer first name and last name must not be blank.")
        if not customer_data.phone:
            raise ValueError("Customer phone must not be blank.")
        for existing in self._storage.values():
            if existing.phone == customer_data.phone and existing.customer_id != customer_data.customer_id:
                raise ValueError(f"Phone number '{customer_data.phone}' is already registered.")
        self._storage[customer_data.customer_id] = customer_data
        return customer_data

    def delete_customer(self, customer_id: int) -> bool:
        return self._storage.pop(customer_id, None) is not None

    def place_customer_order(self, customer_id: int, order: Order) -> Order:
        """Domain operation: record an order on the customer's history."""
        customer = self.get_customer_by_id(customer_id)
        if customer is None:
            raise ValueError(f"Customer ID {customer_id} does not exist.")
        return customer.place_order(order)


class CustomerService(ICustomerService):
    """SQL Server DAO implementation for Customer CRUD operations."""

    connection: Optional[Any] = None

    def __init__(
        self,
        db_context: Optional[DatabaseContext] = None,
        connection: Optional[Any] = None,
    ) -> None:
        if connection is not None:
            CustomerService.connection = connection
            self._db = DatabaseContext(connection=connection)
        elif db_context is not None:
            CustomerService.connection = db_context.connection
            self._db = db_context
        else:
            CustomerService.connection = DBConnection.get_connection()
            self._db = DatabaseContext(connection=CustomerService.connection)

    @staticmethod
    def _row_to_customer(row: Any) -> Customer:
        return Customer(
            customer_id=int(row.CustomerID),
            first_name=row.FirstName,
            last_name=row.LastName,
            phone=row.Phone if row.Phone else None,
            address=row.Address or "",
        )

    def get_customer_by_id(self, customer_id: int) -> Optional[Customer]:
        sql = (
            "SELECT CustomerID, FirstName, LastName, Phone, Address "
            "FROM dbo.Customer WHERE CustomerID = ?"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (customer_id,))
                row = cursor.fetchone()
                return self._row_to_customer(row) if row else None
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching customer {customer_id}: {exc}") from exc

    def get_all_customers(self) -> List[Customer]:
        sql = (
            "SELECT CustomerID, FirstName, LastName, Phone, Address "
            "FROM dbo.Customer ORDER BY CustomerID"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql)
                return [self._row_to_customer(row) for row in cursor.fetchall()]
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching customers: {exc}") from exc

    def add_customer(self, customer_data: Customer) -> Customer:
        if not customer_data.first_name or not customer_data.last_name:
            raise ValueError("Customer first name and last name must not be blank.")
        if not customer_data.phone:
            raise ValueError("Customer phone must not be blank.")

        sql = (
            "INSERT INTO dbo.Customer (FirstName, LastName, Phone, Address) "
            "OUTPUT INSERTED.CustomerID "
            "VALUES (?, ?, ?, ?)"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        customer_data.first_name,
                        customer_data.last_name,
                        customer_data.phone,
                        customer_data.address or None,
                    ),
                )
                new_id = cursor.fetchone()[0]
                customer_data.customer_id = int(new_id)
                return customer_data
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot add customer (duplicate phone '{customer_data.phone}' or constraint violation): {exc}"
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error adding customer: {exc}") from exc

    def update_customer(self, customer_data: Customer) -> Customer:
        if customer_data.customer_id is None:
            raise ValueError("Customer ID is required for update.")
        if not customer_data.first_name or not customer_data.last_name:
            raise ValueError("Customer first name and last name must not be blank.")
        if not customer_data.phone:
            raise ValueError("Customer phone must not be blank.")

        sql = (
            "UPDATE dbo.Customer "
            "SET FirstName = ?, LastName = ?, Phone = ?, Address = ? "
            "WHERE CustomerID = ?"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        customer_data.first_name,
                        customer_data.last_name,
                        customer_data.phone,
                        customer_data.address or None,
                        customer_data.customer_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError(f"Customer ID {customer_data.customer_id} was not found.")
                return customer_data
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot update customer (duplicate phone '{customer_data.phone}' or constraint violation): {exc}"
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(
                f"Database error updating customer {customer_data.customer_id}: {exc}"
            ) from exc

    def delete_customer(self, customer_id: int) -> bool:
        sql = "DELETE FROM dbo.Customer WHERE CustomerID = ?"
        try:
            with self._db.transaction() as cursor:
                cursor.execute(sql, (customer_id,))
                return cursor.rowcount > 0
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot delete Customer ID {customer_id} because existing orders reference it."
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error deleting customer {customer_id}: {exc}") from exc
