"""OrderItem entity representing a line item within a customer order."""

from typing import Optional

from entity.menu_item import MenuItem


class OrderItem:
    """Domain entity linking a MenuItem with a positive quantity."""

    def __init__(
        self,
        order_item_id: Optional[int] = None,
        menu_item: Optional[MenuItem] = None,
        quantity: int = 1,
        order_id: Optional[int] = None,
        item_id: Optional[int] = None,
    ) -> None:
        self._order_item_id: Optional[int] = order_item_id
        self._order_id: Optional[int] = order_id
        self._menu_item: Optional[MenuItem] = None
        self._item_id: Optional[int] = item_id
        self._quantity: int = 1

        self.menu_item = menu_item
        self.quantity = quantity

    @property
    def order_item_id(self) -> Optional[int]:
        return self._order_item_id

    @order_item_id.setter
    def order_item_id(self, value: Optional[int]) -> None:
        self._order_item_id = value

    @property
    def order_id(self) -> Optional[int]:
        return self._order_id

    @order_id.setter
    def order_id(self, value: Optional[int]) -> None:
        self._order_id = value

    @property
    def menu_item(self) -> Optional[MenuItem]:
        return self._menu_item

    @menu_item.setter
    def menu_item(self, value: Optional[MenuItem]) -> None:
        self._menu_item = value
        if value is not None and value.item_id is not None:
            self._item_id = value.item_id

    @property
    def item_id(self) -> Optional[int]:
        if self._menu_item is not None and self._menu_item.item_id is not None:
            return self._menu_item.item_id
        return self._item_id

    @item_id.setter
    def item_id(self, value: Optional[int]) -> None:
        self._item_id = value

    @property
    def quantity(self) -> int:
        return self._quantity

    @quantity.setter
    def quantity(self, value: int) -> None:
        int_qty = int(value)
        if int_qty <= 0:
            raise ValueError("Order item quantity must be greater than zero.")
        self._quantity = int_qty

    def subtotal(self) -> float:
        """Return the line-item subtotal (price * quantity)."""
        if self._menu_item is None:
            return 0.0
        return round(self._menu_item.price * self._quantity, 2)

    def __str__(self) -> str:
        item_label = self._menu_item.item_name if self._menu_item else f"Item#{self.item_id}"
        return f"{item_label} x{self._quantity} = {self.subtotal():.2f}"

    def __repr__(self) -> str:
        return (
            f"OrderItem(order_item_id={self._order_item_id!r}, order_id={self._order_id!r}, "
            f"item_id={self.item_id!r}, quantity={self._quantity!r})"
        )
