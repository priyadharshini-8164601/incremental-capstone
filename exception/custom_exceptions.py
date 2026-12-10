"""Domain-specific exceptions for FoodExpress business and data layers."""


class EmptyOrderError(Exception):
    """Raised when an order is created or placed with zero items."""

    def __init__(self, message: str = "An order must contain at least one item.") -> None:
        super().__init__(message)


class RestaurantAtCapacityError(Exception):
    """Raised when a restaurant's active queue has reached its hourly capacity."""

    def __init__(
        self,
        message: str = "Restaurant is currently at maximum hourly capacity.",
    ) -> None:
        super().__init__(message)


class RiderUnavailableError(Exception):
    """Raised when attempting to assign an order to a BUSY or unavailable rider."""

    def __init__(
        self,
        message: str = "Rider is currently unavailable to accept orders.",
    ) -> None:
        super().__init__(message)


class InvalidMenuItemError(Exception):
    """Raised when an order references a missing or mismatched restaurant menu item."""

    def __init__(
        self,
        message: str = "Menu item is invalid or does not belong to the selected restaurant.",
    ) -> None:
        super().__init__(message)


class OrderNotFoundError(Exception):
    """Raised when a requested order ID cannot be found."""

    def __init__(self, message: str = "Requested order was not found.") -> None:
        super().__init__(message)


class PaymentDeclinedError(Exception):
    """Raised when payment authorization fails during checkout."""

    def __init__(self, message: str = "Payment was declined.") -> None:
        super().__init__(message)


class DeliveryTimeoutError(Exception):
    """Raised when an active order exceeds the maximum allowed delivery window."""

    def __init__(
        self,
        message: str = "Order exceeded the maximum delivery time window.",
    ) -> None:
        super().__init__(message)
