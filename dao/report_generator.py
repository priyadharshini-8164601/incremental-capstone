"""Analytics and reporting engine using collections and comprehensions."""

from collections import Counter, defaultdict
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple

from entity.order import Order
from entity.order_item import OrderItem
from entity.rider import Rider


class ReportGenerator:
    """Generates operational and revenue reports from in-memory or DB collections."""

    def get_top_selling_items(
        self,
        items: Iterable[OrderItem],
        top_n: int = 5,
    ) -> List[Dict[str, object]]:
        """Group order items by menu item, sum quantities, and return top N sellers."""
        if top_n <= 0:
            return []

        quantity_by_item: Counter[Tuple[Optional[int], str]] = Counter()
        for order_item in items:
            item_id = order_item.item_id
            item_name = (
                order_item.menu_item.item_name
                if order_item.menu_item is not None and order_item.menu_item.item_name
                else f"Item #{item_id}"
            )
            quantity_by_item[(item_id, item_name)] += order_item.quantity

        return [
            {
                "item_id": item_id,
                "item_name": item_name,
                "total_quantity": total_qty,
            }
            for (item_id, item_name), total_qty in quantity_by_item.most_common(top_n)
        ]

    def get_busiest_restaurants(
        self,
        orders: Iterable[Order],
        top_n: int = 5,
    ) -> List[Dict[str, object]]:
        """Group orders by restaurant, count orders, and return top N busiest."""
        if top_n <= 0:
            return []

        counts: Counter[Optional[int]] = Counter()
        names: Dict[Optional[int], str] = {}
        for order in orders:
            rest_id = order.restaurant_id
            counts[rest_id] += 1
            if rest_id not in names:
                names[rest_id] = (
                    order.restaurant.name
                    if order.restaurant is not None and order.restaurant.name
                    else f"Restaurant #{rest_id}"
                )

        return [
            {
                "restaurant_id": rest_id,
                "restaurant_name": names[rest_id],
                "order_count": count,
            }
            for rest_id, count in counts.most_common(top_n)
        ]

    def get_average_delivery_time_by_restaurant(
        self,
        orders: Iterable[Order],
    ) -> Dict[Optional[int], Optional[float]]:
        """
        Group delivered orders by restaurant and compute average delivery duration (minutes).

        Restaurants present in `orders` with zero delivered orders (or missing delivery
        timestamps) map to None so callers never encounter ZeroDivisionError.
        """
        durations_by_restaurant: Dict[Optional[int], List[float]] = defaultdict(list)
        seen_restaurants: set[Optional[int]] = set()

        for order in orders:
            rest_id = order.restaurant_id
            seen_restaurants.add(rest_id)
            if (
                order.status.strip().upper() == "DELIVERED"
                and order.delivered_at is not None
                and order.order_date is not None
                and order.delivered_at >= order.order_date
            ):
                minutes = (order.delivered_at - order.order_date).total_seconds() / 60.0
                durations_by_restaurant[rest_id].append(minutes)

        return {
            rest_id: (
                round(sum(durations_by_restaurant[rest_id]) / len(durations_by_restaurant[rest_id]), 2)
                if durations_by_restaurant[rest_id]
                else None
            )
            for rest_id in sorted(seen_restaurants, key=lambda x: (x is None, x or 0))
        }

    def get_idle_riders(
        self,
        riders: Iterable[Rider],
        idle_threshold_minutes: float = 30.0,
        now: Optional[datetime] = None,
    ) -> List[Dict[str, object]]:
        """Return AVAILABLE riders whose idle duration exceeds the configured threshold."""
        current_time = now or datetime.now()
        idle_riders: List[Dict[str, object]] = []

        for rider in riders:
            if rider.status.strip().upper() != "AVAILABLE" or rider.idle_since is None:
                continue
            idle_minutes = (current_time - rider.idle_since).total_seconds() / 60.0
            if idle_minutes > idle_threshold_minutes:
                idle_riders.append(
                    {
                        "rider_id": rider.rider_id,
                        "rider_name": rider.get_full_name(),
                        "vehicle_type": rider.vehicle_type,
                        "idle_minutes": round(idle_minutes, 2),
                    }
                )

        return sorted(idle_riders, key=lambda r: float(r["idle_minutes"]), reverse=True)

    def get_revenue_by_restaurant(
        self,
        orders: Iterable[Order],
        exclude_cancelled: bool = False,
    ) -> Dict[Optional[int], float]:
        """Group orders by restaurant and sum TotalAmount."""
        totals: Dict[Optional[int], float] = defaultdict(float)
        for order in orders:
            if exclude_cancelled and order.status.strip().upper() == "CANCELLED":
                continue
            totals[order.restaurant_id] = round(
                totals[order.restaurant_id] + float(order.total_amount), 2
            )
        return dict(sorted(totals.items(), key=lambda kv: kv[1], reverse=True))

    def get_frequent_customers(
        self,
        orders: Iterable[Order],
        min_orders: int = 1,
    ) -> List[Dict[str, object]]:
        """Group orders by customer and return those with more than min_orders."""
        order_counts: Counter[Optional[int]] = Counter()
        customer_names: Dict[Optional[int], str] = {}

        for order in orders:
            cust_id = order.customer_id
            order_counts[cust_id] += 1
            if cust_id not in customer_names:
                customer_names[cust_id] = (
                    order.customer.get_full_name()
                    if order.customer is not None and order.customer.get_full_name()
                    else f"Customer #{cust_id}"
                )

        frequent = [
            {
                "customer_id": cust_id,
                "customer_name": customer_names[cust_id],
                "order_count": count,
            }
            for cust_id, count in order_counts.items()
            if count > min_orders
        ]
        return sorted(frequent, key=lambda entry: int(entry["order_count"]), reverse=True)
