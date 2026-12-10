"""Customer entity extending Person."""

from typing import TYPE_CHECKING, List, Optional

from entity.person import Person
from entity.value_objects import Coordinate

if TYPE_CHECKING:
    from entity.order import Order


class Customer(Person):
    """Domain entity representing a FoodExpress customer."""

    def __init__(
        self,
        customer_id: Optional[int] = None,
        first_name: str = "",
        last_name: str = "",
        phone: Optional[str] = None,
        address: str = "",
        order_history: Optional[List["Order"]] = None,
        location: Optional[Coordinate] = None,
    ) -> None:
        super().__init__(first_name=first_name, last_name=last_name, phone=phone)
        self._customer_id: Optional[int] = customer_id
        self._address: str = ""
        self._order_history: List["Order"] = list(order_history) if order_history else []
        self._location: Optional[Coordinate] = location

        self.address = address

    @property
    def customer_id(self) -> Optional[int]:
        return self._customer_id

    @customer_id.setter
    def customer_id(self, value: Optional[int]) -> None:
        self._customer_id = value

    @property
    def address(self) -> str:
        return self._address

    @address.setter
    def address(self, value: str) -> None:
        self._address = (value or "").strip()

    @property
    def order_history(self) -> List["Order"]:
        return list(self._order_history)

    @order_history.setter
    def order_history(self, value: List["Order"]) -> None:
        self._order_history = list(value)

    @property
    def location(self) -> Optional[Coordinate]:
        return self._location

    @location.setter
    def location(self, value: Optional[Coordinate]) -> None:
        self._location = value

    def place_order(self, order: "Order") -> "Order":
        """Place an order on behalf of this customer and record it in history."""
        if order.customer is None:
            order.customer = self
        order.calculate_total()
        if order not in self._order_history:
            self._order_history.append(order)
        return order

    def get_role_summary(self) -> str:
        return (
            f"Customer #{self._customer_id}: {self.get_full_name()} | "
            f"Orders Placed: {len(self._order_history)}"
        )

    def describe_activity(self) -> str:
        return f"Customer {self.get_full_name()} browsing and placing orders from {self._address or 'N/A'}."

    def __str__(self) -> str:
        return (
            f"Customer(id={self._customer_id}, name={self.get_full_name()!r}, "
            f"phone={self._phone!r}, address={self._address!r})"
        )

    def __repr__(self) -> str:
        return (
            f"Customer(customer_id={self._customer_id!r}, first_name={self._first_name!r}, "
            f"last_name={self._last_name!r}, phone={self._phone!r}, address={self._address!r})"
        )
