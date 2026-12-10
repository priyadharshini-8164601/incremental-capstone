"""Restaurant entity managing menu items and hourly order capacity."""

from typing import TYPE_CHECKING, List, Optional

from entity.menu_item import MenuItem
from entity.value_objects import Coordinate
from exception.custom_exceptions import InvalidMenuItemError, RestaurantAtCapacityError

if TYPE_CHECKING:
    from entity.order import Order


class Restaurant:
    """Domain entity representing a FoodExpress partner restaurant."""

    def __init__(
        self,
        restaurant_id: Optional[int] = None,
        name: str = "",
        cuisine: str = "",
        city: str = "",
        capacity_per_hour: int = 10,
        menu: Optional[List[MenuItem]] = None,
        current_queue_size: int = 0,
        location: Optional[Coordinate] = None,
    ) -> None:
        self._restaurant_id: Optional[int] = restaurant_id
        self._name: str = ""
        self._cuisine: str = ""
        self._city: str = ""
        self._capacity_per_hour: int = 10
        self._menu: List[MenuItem] = list(menu) if menu else []
        self._current_queue_size: int = 0
        self._location: Optional[Coordinate] = location

        self.name = name
        self.cuisine = cuisine
        self.city = city
        self.capacity_per_hour = capacity_per_hour
        self.current_queue_size = current_queue_size

    @property
    def restaurant_id(self) -> Optional[int]:
        return self._restaurant_id

    @restaurant_id.setter
    def restaurant_id(self, value: Optional[int]) -> None:
        self._restaurant_id = value

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = (value or "").strip()

    @property
    def cuisine(self) -> str:
        return self._cuisine

    @cuisine.setter
    def cuisine(self, value: str) -> None:
        self._cuisine = (value or "").strip()

    @property
    def city(self) -> str:
        return self._city

    @city.setter
    def city(self, value: str) -> None:
        self._city = (value or "").strip()

    @property
    def capacity_per_hour(self) -> int:
        return self._capacity_per_hour

    @capacity_per_hour.setter
    def capacity_per_hour(self, value: int) -> None:
        int_cap = int(value)
        if int_cap < 0:
            raise ValueError("Capacity per hour must be non-negative.")
        self._capacity_per_hour = int_cap

    @property
    def menu(self) -> List[MenuItem]:
        return list(self._menu)

    @menu.setter
    def menu(self, value: List[MenuItem]) -> None:
        self._menu = list(value)

    @property
    def current_queue_size(self) -> int:
        return self._current_queue_size

    @current_queue_size.setter
    def current_queue_size(self, value: int) -> None:
        int_queue = int(value)
        if int_queue < 0:
            raise ValueError("Current queue size must be non-negative.")
        if self._capacity_per_hour >= 0 and int_queue > self._capacity_per_hour:
            raise RestaurantAtCapacityError(
                f"Restaurant '{self._name}' queue size ({int_queue}) cannot exceed "
                f"hourly capacity ({self._capacity_per_hour})."
            )
        self._current_queue_size = int_queue

    @property
    def location(self) -> Optional[Coordinate]:
        return self._location

    @location.setter
    def location(self, value: Optional[Coordinate]) -> None:
        self._location = value

    def is_at_capacity(self) -> bool:
        """Return True if current queue size has reached hourly capacity."""
        return self._current_queue_size >= self._capacity_per_hour

    def accept_order(self, order: "Order") -> None:
        """Validate restaurant capacity and menu ownership before accepting an order."""
        if self.is_at_capacity():
            raise RestaurantAtCapacityError(
                f"Restaurant '{self._name}' is at capacity "
                f"({self._current_queue_size}/{self._capacity_per_hour})."
            )
        if self._restaurant_id is not None:
            for item in order.items:
                menu_item = item.menu_item
                if (
                    menu_item is not None
                    and menu_item.restaurant_id is not None
                    and menu_item.restaurant_id != self._restaurant_id
                ):
                    raise InvalidMenuItemError(
                        f"Menu item '{menu_item.item_name}' (Restaurant #{menu_item.restaurant_id}) "
                        f"does not belong to '{self._name}' (Restaurant #{self._restaurant_id})."
                    )
        self._current_queue_size += 1

    def __str__(self) -> str:
        return (
            f"Restaurant(id={self._restaurant_id}, name={self._name!r}, "
            f"cuisine={self._cuisine!r}, city={self._city!r}, "
            f"queue={self._current_queue_size}/{self._capacity_per_hour})"
        )

    def __repr__(self) -> str:
        return (
            f"Restaurant(restaurant_id={self._restaurant_id!r}, name={self._name!r}, "
            f"cuisine={self._cuisine!r}, city={self._city!r}, "
            f"capacity_per_hour={self._capacity_per_hour!r}, "
            f"current_queue_size={self._current_queue_size!r})"
        )
