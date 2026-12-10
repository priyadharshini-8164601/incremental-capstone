"""MenuItem entity representing a food item offered by a restaurant."""

from decimal import Decimal
from typing import Optional, Union


PriceType = Union[int, float, Decimal]


class MenuItem:
    """Domain entity for a restaurant menu item."""

    def __init__(
        self,
        item_id: Optional[int] = None,
        restaurant_id: Optional[int] = None,
        item_name: str = "",
        price: PriceType = 0.0,
    ) -> None:
        self._item_id: Optional[int] = item_id
        self._restaurant_id: Optional[int] = restaurant_id
        self._item_name: str = ""
        self._price: float = 0.0

        self.item_name = item_name
        self.price = price

    @property
    def item_id(self) -> Optional[int]:
        return self._item_id

    @item_id.setter
    def item_id(self, value: Optional[int]) -> None:
        self._item_id = value

    @property
    def restaurant_id(self) -> Optional[int]:
        return self._restaurant_id

    @restaurant_id.setter
    def restaurant_id(self, value: Optional[int]) -> None:
        self._restaurant_id = value

    @property
    def item_name(self) -> str:
        return self._item_name

    @item_name.setter
    def item_name(self, value: str) -> None:
        self._item_name = (value or "").strip()

    @property
    def price(self) -> float:
        return self._price

    @price.setter
    def price(self, value: PriceType) -> None:
        numeric_price = float(value)
        if numeric_price < 0:
            raise ValueError("Menu item price must be non-negative.")
        self._price = round(numeric_price, 2)

    def update_price(self, new_price: PriceType) -> None:
        """Update menu item price after validating non-negative constraint."""
        self.price = new_price

    def __str__(self) -> str:
        return f"MenuItem(id={self._item_id}, name={self._item_name!r}, price={self._price:.2f})"

    def __repr__(self) -> str:
        return (
            f"MenuItem(item_id={self._item_id!r}, restaurant_id={self._restaurant_id!r}, "
            f"item_name={self._item_name!r}, price={self._price!r})"
        )
