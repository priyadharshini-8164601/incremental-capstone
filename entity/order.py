"""Order entity composing Customer, Restaurant, Rider, and OrderItem objects."""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Union

from entity.customer import Customer
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider
from exception.custom_exceptions import EmptyOrderError, RiderUnavailableError


AmountType = Union[int, float, Decimal]


class Order:
    """Domain entity representing a FoodExpress customer order."""

    def __init__(
        self,
        order_id: Optional[int] = None,
        customer: Optional[Customer] = None,
        restaurant: Optional[Restaurant] = None,
        items: Optional[List[OrderItem]] = None,
        rider: Optional[Rider] = None,
        order_date: Optional[datetime] = None,
        status: str = "Placed",
        total_amount: Optional[AmountType] = None,
        customer_id: Optional[int] = None,
        restaurant_id: Optional[int] = None,
        rider_id: Optional[int] = None,
        delivered_at: Optional[datetime] = None,
        estimated_minutes: Optional[float] = None,
        allow_empty: bool = False,
    ) -> None:
        self._order_id: Optional[int] = order_id
        self._customer: Optional[Customer] = customer
        self._restaurant: Optional[Restaurant] = restaurant
        self._customer_id: Optional[int] = (
            customer.customer_id if customer and customer.customer_id is not None else customer_id
        )
        self._restaurant_id: Optional[int] = (
            restaurant.restaurant_id if restaurant and restaurant.restaurant_id is not None else restaurant_id
        )
        self._rider: Optional[Rider] = rider
        self._rider_id: Optional[int] = (
            rider.rider_id if rider and rider.rider_id is not None else rider_id
        )
        self._items: List[OrderItem] = []
        self._order_date: datetime = order_date if order_date is not None else datetime.now()
        self._status: str = (status or "Placed").strip() or "Placed"
        self._total_amount: float = 0.0
        self._delivered_at: Optional[datetime] = delivered_at
        self._estimated_minutes: Optional[float] = estimated_minutes

        if items is not None:
            if len(items) == 0 and not allow_empty:
                raise EmptyOrderError("An order must contain at least one item.")
            self._items = list(items)
        elif not allow_empty and (customer is not None or restaurant is not None):
            raise EmptyOrderError("An order must contain at least one item.")

        if total_amount is not None:
            self._total_amount = round(float(total_amount), 2)
        elif self._items:
            self.calculate_total()

    @property
    def order_id(self) -> Optional[int]:
        return self._order_id

    @order_id.setter
    def order_id(self, value: Optional[int]) -> None:
        self._order_id = value

    @property
    def customer(self) -> Optional[Customer]:
        return self._customer

    @customer.setter
    def customer(self, value: Optional[Customer]) -> None:
        self._customer = value
        if value is not None and value.customer_id is not None:
            self._customer_id = value.customer_id

    @property
    def customer_id(self) -> Optional[int]:
        if self._customer is not None and self._customer.customer_id is not None:
            return self._customer.customer_id
        return self._customer_id

    @customer_id.setter
    def customer_id(self, value: Optional[int]) -> None:
        self._customer_id = value

    @property
    def restaurant(self) -> Optional[Restaurant]:
        return self._restaurant

    @restaurant.setter
    def restaurant(self, value: Optional[Restaurant]) -> None:
        self._restaurant = value
        if value is not None and value.restaurant_id is not None:
            self._restaurant_id = value.restaurant_id

    @property
    def restaurant_id(self) -> Optional[int]:
        if self._restaurant is not None and self._restaurant.restaurant_id is not None:
            return self._restaurant.restaurant_id
        return self._restaurant_id

    @restaurant_id.setter
    def restaurant_id(self, value: Optional[int]) -> None:
        self._restaurant_id = value

    @property
    def items(self) -> List[OrderItem]:
        return list(self._items)

    @items.setter
    def items(self, value: List[OrderItem]) -> None:
        if not value:
            raise EmptyOrderError("An order must contain at least one item.")
        self._items = list(value)

    @property
    def rider(self) -> Optional[Rider]:
        return self._rider

    @rider.setter
    def rider(self, value: Optional[Rider]) -> None:
        if value is None:
            self._rider = None
            return
        self.assign_rider(value)

    @property
    def rider_id(self) -> Optional[int]:
        if self._rider is not None and self._rider.rider_id is not None:
            return self._rider.rider_id
        return self._rider_id

    @rider_id.setter
    def rider_id(self, value: Optional[int]) -> None:
        self._rider_id = value

    @property
    def order_date(self) -> datetime:
        return self._order_date

    @order_date.setter
    def order_date(self, value: datetime) -> None:
        self._order_date = value

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        cleaned = (value or "").strip()
        self._status = cleaned if cleaned else "Placed"

    @property
    def total_amount(self) -> float:
        return self._total_amount

    @total_amount.setter
    def total_amount(self, value: AmountType) -> None:
        numeric_total = float(value)
        if numeric_total < 0:
            raise ValueError("Total amount must be non-negative.")
        self._total_amount = round(numeric_total, 2)

    @property
    def delivered_at(self) -> Optional[datetime]:
        return self._delivered_at

    @delivered_at.setter
    def delivered_at(self, value: Optional[datetime]) -> None:
        self._delivered_at = value

    @property
    def estimated_minutes(self) -> Optional[float]:
        return self._estimated_minutes

    @estimated_minutes.setter
    def estimated_minutes(self, value: Optional[float]) -> None:
        self._estimated_minutes = value

    def _set_rider_internal(self, rider: Rider) -> None:
        self._rider = rider
        if rider.rider_id is not None:
            self._rider_id = rider.rider_id

    def _mark_delivered_internal(self) -> None:
        self._status = "Delivered"
        if self._delivered_at is None:
            self._delivered_at = datetime.now()

    def add_item(self, item: OrderItem) -> None:
        """Append an OrderItem to the order and refresh total."""
        self._items.append(item)
        self.calculate_total()

    def calculate_total(self) -> float:
        """Calculate and store total order amount from order items."""
        if not self._items:
            raise EmptyOrderError("Cannot calculate total for an order with zero items.")
        self._total_amount = round(sum(item.subtotal() for item in self._items), 2)
        return self._total_amount

    def assign_rider(self, rider: Optional[Rider]) -> None:
        """Assign an AVAILABLE rider to this order; reject BUSY or unavailable riders."""
        if rider is None:
            raise RiderUnavailableError("Cannot assign a null rider to an order.")
        if rider.status.strip().upper() == "BUSY" or not rider.is_available():
            reason = "is BUSY" if rider.status.strip().upper() == "BUSY" else "is unavailable"
            raise RiderUnavailableError(
                f"Cannot assign Order #{self._order_id} to Rider "
                f"'{rider.get_full_name()}': rider {reason} (status='{rider.status}')."
            )
        rider.accept_order(self)
        self._set_rider_internal(rider)

    def mark_delivered(self) -> None:
        """Mark the order as delivered and release the assigned rider if applicable."""
        self._mark_delivered_internal()
        if self._rider is not None and self._rider.current_order is self:
            self._rider.complete_delivery()

    def __str__(self) -> str:
        return (
            f"Order(id={self._order_id}, customer_id={self.customer_id}, "
            f"restaurant_id={self.restaurant_id}, rider_id={self.rider_id}, "
            f"status={self._status!r}, total={self._total_amount:.2f})"
        )

    def __repr__(self) -> str:
        return (
            f"Order(order_id={self._order_id!r}, customer_id={self.customer_id!r}, "
            f"restaurant_id={self.restaurant_id!r}, rider_id={self.rider_id!r}, "
            f"status={self._status!r}, total_amount={self._total_amount!r})"
        )
