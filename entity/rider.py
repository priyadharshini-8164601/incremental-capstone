"""Rider entity extending Person."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from entity.person import Person
from entity.value_objects import Coordinate
from exception.custom_exceptions import RiderUnavailableError

if TYPE_CHECKING:
    from entity.order import Order


class Rider(Person):
    """Domain entity representing a FoodExpress delivery rider."""

    def __init__(
        self,
        rider_id: Optional[int] = None,
        first_name: str = "",
        last_name: str = "",
        phone: Optional[str] = None,
        vehicle_type: str = "",
        status: str = "Offline",
        current_order: Optional["Order"] = None,
        location: Optional[Coordinate] = None,
        idle_since: Optional[datetime] = None,
    ) -> None:
        super().__init__(first_name=first_name, last_name=last_name, phone=phone)
        self._rider_id: Optional[int] = rider_id
        self._vehicle_type: str = ""
        self._status: str = "Offline"
        self._current_order: Optional["Order"] = current_order
        self._location: Optional[Coordinate] = location
        self._idle_since: Optional[datetime] = idle_since

        self.vehicle_type = vehicle_type
        self.status = status

    @property
    def rider_id(self) -> Optional[int]:
        return self._rider_id

    @rider_id.setter
    def rider_id(self, value: Optional[int]) -> None:
        self._rider_id = value

    @property
    def vehicle_type(self) -> str:
        return self._vehicle_type

    @vehicle_type.setter
    def vehicle_type(self, value: str) -> None:
        self._vehicle_type = (value or "").strip()

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        cleaned = (value or "").strip()
        self._status = cleaned if cleaned else "Offline"

    @property
    def current_order(self) -> Optional["Order"]:
        return self._current_order

    @current_order.setter
    def current_order(self, value: Optional["Order"]) -> None:
        self._current_order = value

    @property
    def location(self) -> Optional[Coordinate]:
        return self._location

    @location.setter
    def location(self, value: Optional[Coordinate]) -> None:
        self._location = value

    @property
    def idle_since(self) -> Optional[datetime]:
        return self._idle_since

    @idle_since.setter
    def idle_since(self, value: Optional[datetime]) -> None:
        self._idle_since = value

    def is_available(self) -> bool:
        """Return True only when the rider is AVAILABLE and has no active order."""
        return self._status.strip().upper() == "AVAILABLE" and self._current_order is None

    def accept_order(self, order: "Order") -> None:
        """Accept a delivery order unless the rider is BUSY or unavailable."""
        normalized_status = self._status.strip().upper()
        if normalized_status == "BUSY" or self._current_order is not None:
            raise RiderUnavailableError(
                f"Rider {self.get_full_name()} (ID={self._rider_id}) is BUSY and cannot accept another order."
            )
        if normalized_status != "AVAILABLE":
            raise RiderUnavailableError(
                f"Rider {self.get_full_name()} (ID={self._rider_id}) has status '{self._status}' and is unavailable."
            )
        self._current_order = order
        self._status = "Busy"
        self._idle_since = None
        if order.rider is not self:
            order._set_rider_internal(self)

    def complete_delivery(self) -> Optional["Order"]:
        """Complete the rider's current delivery and mark rider AVAILABLE."""
        completed = self._current_order
        self._current_order = None
        self._status = "Available"
        self._idle_since = datetime.now()
        if completed is not None and completed.status.strip().upper() != "DELIVERED":
            completed._mark_delivered_internal()
        return completed

    def get_role_summary(self) -> str:
        return (
            f"Rider #{self._rider_id}: {self.get_full_name()} | "
            f"Vehicle: {self._vehicle_type or 'N/A'} | Status: {self._status}"
        )

    def describe_activity(self) -> str:
        if self._current_order is not None:
            return f"Rider {self.get_full_name()} delivering Order #{self._current_order.order_id}."
        return f"Rider {self.get_full_name()} is {self._status} on {self._vehicle_type or 'vehicle'}."

    def __str__(self) -> str:
        return (
            f"Rider(id={self._rider_id}, name={self.get_full_name()!r}, "
            f"vehicle={self._vehicle_type!r}, status={self._status!r})"
        )

    def __repr__(self) -> str:
        return (
            f"Rider(rider_id={self._rider_id!r}, first_name={self._first_name!r}, "
            f"last_name={self._last_name!r}, vehicle_type={self._vehicle_type!r}, "
            f"status={self._status!r})"
        )
