"""Rider service contract and in-memory / SQL Server implementations."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import pyodbc

from dao.database_context import DatabaseContext
from entity.order import Order
from entity.rider import Rider
from util.db_connection import DBConnection


class IRiderService(ABC):
    """Abstract service contract for Rider CRUD and delivery operations."""

    @abstractmethod
    def get_rider_by_id(self, rider_id: int) -> Optional[Rider]:
        """Retrieve a rider by ID, or None if not found."""

    @abstractmethod
    def get_all_riders(self) -> List[Rider]:
        """Retrieve all riders."""

    @abstractmethod
    def add_rider(self, rider_data: Rider) -> Rider:
        """Create a new rider record and return it with assigned ID."""

    @abstractmethod
    def update_rider(self, rider_data: Rider) -> Rider:
        """Update an existing rider record."""

    @abstractmethod
    def delete_rider(self, rider_id: int) -> bool:
        """Delete a rider record by ID; return True if deleted."""


class InMemoryRiderService(IRiderService):
    """Collection-based in-memory RiderService for Sprint 3 business logic."""

    def __init__(self, initial_riders: Optional[List[Rider]] = None) -> None:
        self._storage: Dict[int, Rider] = {}
        self._next_id: int = 1
        if initial_riders:
            for rider in initial_riders:
                self.add_rider(rider)

    def get_rider_by_id(self, rider_id: int) -> Optional[Rider]:
        return self._storage.get(rider_id)

    def get_all_riders(self) -> List[Rider]:
        return list(self._storage.values())

    def get_available_riders(self) -> List[Rider]:
        """Return all riders currently AVAILABLE."""
        return [rider for rider in self._storage.values() if rider.is_available()]

    def add_rider(self, rider_data: Rider) -> Rider:
        if not rider_data.first_name or not rider_data.last_name:
            raise ValueError("Rider first name and last name must not be blank.")
        if rider_data.rider_id is None:
            rider_data.rider_id = self._next_id
            self._next_id += 1
        else:
            self._next_id = max(self._next_id, rider_data.rider_id + 1)
        self._storage[rider_data.rider_id] = rider_data
        return rider_data

    def update_rider(self, rider_data: Rider) -> Rider:
        if rider_data.rider_id is None or rider_data.rider_id not in self._storage:
            raise ValueError(f"Rider ID {rider_data.rider_id} does not exist.")
        if not rider_data.first_name or not rider_data.last_name:
            raise ValueError("Rider first name and last name must not be blank.")
        self._storage[rider_data.rider_id] = rider_data
        return rider_data

    def delete_rider(self, rider_id: int) -> bool:
        return self._storage.pop(rider_id, None) is not None

    def accept_order(self, rider_id: int, order: Order) -> Rider:
        """Domain operation: assign an order to a rider using availability rules."""
        rider = self.get_rider_by_id(rider_id)
        if rider is None:
            raise ValueError(f"Rider ID {rider_id} does not exist.")
        rider.accept_order(order)
        return rider

    def complete_delivery(self, rider_id: int) -> Optional[Order]:
        """Domain operation: complete active delivery and free the rider."""
        rider = self.get_rider_by_id(rider_id)
        if rider is None:
            raise ValueError(f"Rider ID {rider_id} does not exist.")
        return rider.complete_delivery()


class RiderService(IRiderService):
    """SQL Server DAO implementation for Rider CRUD and delivery operations."""

    connection: Optional[Any] = None

    def __init__(
        self,
        db_context: Optional[DatabaseContext] = None,
        connection: Optional[Any] = None,
    ) -> None:
        if connection is not None:
            RiderService.connection = connection
            self._db = DatabaseContext(connection=connection)
        elif db_context is not None:
            RiderService.connection = db_context.connection
            self._db = db_context
        else:
            RiderService.connection = DBConnection.get_connection()
            self._db = DatabaseContext(connection=RiderService.connection)

    @staticmethod
    def _row_to_rider(row: Any) -> Rider:
        # dbo.Rider does not store Phone in Sprint 1 schema; leave phone unset (None)
        return Rider(
            rider_id=int(row.RiderID),
            first_name=row.FirstName,
            last_name=row.LastName,
            phone=None,
            vehicle_type=row.VehicleType or "",
            status=row.Status or "Offline",
        )

    def get_rider_by_id(self, rider_id: int) -> Optional[Rider]:
        sql = (
            "SELECT RiderID, FirstName, LastName, VehicleType, Status "
            "FROM dbo.Rider WHERE RiderID = ?"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql, (rider_id,))
                row = cursor.fetchone()
                return self._row_to_rider(row) if row else None
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching rider {rider_id}: {exc}") from exc

    def get_all_riders(self) -> List[Rider]:
        sql = (
            "SELECT RiderID, FirstName, LastName, VehicleType, Status "
            "FROM dbo.Rider ORDER BY RiderID"
        )
        try:
            with self._db.cursor() as cursor:
                cursor.execute(sql)
                return [self._row_to_rider(row) for row in cursor.fetchall()]
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error fetching riders: {exc}") from exc

    def add_rider(self, rider_data: Rider) -> Rider:
        if not rider_data.first_name or not rider_data.last_name:
            raise ValueError("Rider first name and last name must not be blank.")
        sql = (
            "INSERT INTO dbo.Rider (FirstName, LastName, VehicleType, Status) "
            "OUTPUT INSERTED.RiderID "
            "VALUES (?, ?, ?, ?)"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        rider_data.first_name,
                        rider_data.last_name,
                        rider_data.vehicle_type or None,
                        rider_data.status or "Offline",
                    ),
                )
                new_id = cursor.fetchone()[0]
                rider_data.rider_id = int(new_id)
                return rider_data
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error adding rider: {exc}") from exc

    def update_rider(self, rider_data: Rider) -> Rider:
        if rider_data.rider_id is None:
            raise ValueError("Rider ID is required for update.")
        if not rider_data.first_name or not rider_data.last_name:
            raise ValueError("Rider first name and last name must not be blank.")
        sql = (
            "UPDATE dbo.Rider "
            "SET FirstName = ?, LastName = ?, VehicleType = ?, Status = ? "
            "WHERE RiderID = ?"
        )
        try:
            with self._db.transaction() as cursor:
                cursor.execute(
                    sql,
                    (
                        rider_data.first_name,
                        rider_data.last_name,
                        rider_data.vehicle_type or None,
                        rider_data.status or "Offline",
                        rider_data.rider_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError(f"Rider ID {rider_data.rider_id} was not found.")
                return rider_data
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error updating rider {rider_data.rider_id}: {exc}") from exc

    def delete_rider(self, rider_id: int) -> bool:
        sql = "DELETE FROM dbo.Rider WHERE RiderID = ?"
        try:
            with self._db.transaction() as cursor:
                cursor.execute(sql, (rider_id,))
                return cursor.rowcount > 0
        except pyodbc.IntegrityError as exc:
            raise ValueError(
                f"Cannot delete Rider ID {rider_id} because existing orders reference them."
            ) from exc
        except pyodbc.Error as exc:
            raise RuntimeError(f"Database error deleting rider {rider_id}: {exc}") from exc

    def update_rider_status(self, rider_id: int, new_status: str) -> Rider:
        """Domain operation: update a rider's status in SQL Server."""
        rider = self.get_rider_by_id(rider_id)
        if rider is None:
            raise ValueError(f"Rider ID {rider_id} does not exist.")
        rider.status = new_status
        return self.update_rider(rider)
