"""Delivery monitoring service detecting delivery SLA timeouts."""

from datetime import datetime
from typing import Iterable, List, Optional

from entity.order import Order
from exception.custom_exceptions import DeliveryTimeoutError


class DeliveryMonitorService:
    """Service that checks active orders for delivery window timeouts."""

    TERMINAL_STATUSES = {"DELIVERED", "CANCELLED", "PENDINGPAYMENT"}

    def __init__(self, max_delivery_minutes: float = 45.0) -> None:
        if max_delivery_minutes <= 0:
            raise ValueError("Maximum delivery window must be positive.")
        self.max_delivery_minutes = float(max_delivery_minutes)

    def get_timed_out_orders(
        self,
        orders: Iterable[Order],
        now: Optional[datetime] = None,
    ) -> List[Order]:
        """Return all active orders that have exceeded the delivery time window."""
        current_time = now or datetime.now()
        timed_out: List[Order] = []
        for order in orders:
            if order.status.strip().upper() in self.TERMINAL_STATUSES:
                continue
            elapsed_minutes = (current_time - order.order_date).total_seconds() / 60.0
            if elapsed_minutes > self.max_delivery_minutes:
                timed_out.append(order)
        return timed_out

    def check_timeouts(
        self,
        orders: Iterable[Order],
        now: Optional[datetime] = None,
    ) -> List[Order]:
        """Raise DeliveryTimeoutError if any active order exceeds the delivery window."""
        timed_out = self.get_timed_out_orders(orders, now=now)
        if timed_out:
            first_order = timed_out[0]
            current_time = now or datetime.now()
            elapsed = (current_time - first_order.order_date).total_seconds() / 60.0
            raise DeliveryTimeoutError(
                f"Order #{first_order.order_id} exceeded delivery window "
                f"({elapsed:.1f} min > {self.max_delivery_minutes:.1f} min). "
                f"Escalating {len(timed_out)} order(s) to dispatcher."
            )
        return []
