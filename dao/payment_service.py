"""Payment service handling checkout authorization and decline handling."""

from typing import Dict

from entity.order import Order
from exception.custom_exceptions import PaymentDeclinedError


class PaymentService:
    """Service responsible for validating and charging customer order payments."""

    def charge(
        self,
        order: Order,
        amount: float,
        payment_authorized: bool = True,
        card_last4: str = "4242",
    ) -> Dict[str, object]:
        """Charge the specified amount for an order or raise PaymentDeclinedError."""
        if amount <= 0:
            order.status = "PendingPayment"
            raise PaymentDeclinedError(
                f"Payment declined for Order #{order.order_id}: charge amount ({amount:.2f}) must be positive."
            )
        if not payment_authorized or not card_last4 or len(card_last4.strip()) < 4:
            order.status = "PendingPayment"
            raise PaymentDeclinedError(
                f"Payment declined for Order #{order.order_id} (card ending {card_last4!r}). "
                "Order held in PendingPayment state."
            )
        return {
            "order_id": order.order_id,
            "amount_charged": round(float(amount), 2),
            "card_last4": card_last4.strip()[-4:],
            "status": "Authorized",
        }
