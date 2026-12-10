"""Unit tests for ReportGenerator (TC08, TC09, and edge cases)."""

from datetime import datetime, timedelta

from dao.report_generator import ReportGenerator
from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider


def test_tc08_idle_riders_and_frequent_customers_with_empty_inputs():
    reporter = ReportGenerator()
    assert reporter.get_idle_riders([]) == []
    assert reporter.get_frequent_customers([], min_orders=1) == []

    now = datetime(2026, 12, 9, 15, 0, 0)
    r_idle_long = Rider(
        1, "Amit", "Verma", "9811112222", "Bike", "Available",
        idle_since=now - timedelta(minutes=50),
    )
    r_idle_short = Rider(
        2, "Kiran", "Rao", "9822223333", "Scooter", "Available",
        idle_since=now - timedelta(minutes=10),
    )
    r_busy_long = Rider(
        3, "Ravi", "Kumar", "9833334444", "Bike", "Busy",
        idle_since=now - timedelta(minutes=90),
    )

    idle = reporter.get_idle_riders(
        [r_idle_long, r_idle_short, r_busy_long], idle_threshold_minutes=30.0, now=now
    )
    assert len(idle) == 1
    assert idle[0]["rider_id"] == 1

    c1 = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    c2 = Customer(2, "Priya", "Patel", "9823456789", "Mumbai")
    orders = [
        Order(1, customer=c1, restaurant_id=1, total_amount=100, allow_empty=True),
        Order(2, customer=c1, restaurant_id=1, total_amount=200, allow_empty=True),
        Order(3, customer=c1, restaurant_id=2, total_amount=150, allow_empty=True),
        Order(4, customer=c2, restaurant_id=1, total_amount=120, allow_empty=True),
    ]
    frequent = reporter.get_frequent_customers(orders, min_orders=2)
    assert len(frequent) == 1
    assert frequent[0]["customer_id"] == 1
    assert frequent[0]["order_count"] == 3


def test_tc09_top_selling_revenue_busiest_and_avg_delivery_time():
    reporter = ReportGenerator()
    assert reporter.get_top_selling_items([], top_n=3) == []
    assert reporter.get_busiest_restaurants([], top_n=3) == []
    assert reporter.get_revenue_by_restaurant([]) == {}
    assert reporter.get_average_delivery_time_by_restaurant([]) == {}

    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    idli = MenuItem(2, 1, "Idli Sambar", 60.0)
    biryani = MenuItem(5, 2, "Chicken Biryani", 220.0)

    items = [
        OrderItem(1, dosa, 3, order_id=1),
        OrderItem(2, dosa, 2, order_id=2),
        OrderItem(3, biryani, 4, order_id=3),
        OrderItem(4, idli, 1, order_id=1),
    ]
    top_items = reporter.get_top_selling_items(items, top_n=2)
    assert top_items[0]["item_id"] == 1
    assert top_items[0]["total_quantity"] == 5
    assert top_items[1]["item_id"] == 5
    assert top_items[1]["total_quantity"] == 4

    r1 = Restaurant(1, "Spice Garden", "South Indian", "Chennai", 20)
    r2 = Restaurant(2, "Biryani House", "North Indian", "Hyderabad", 20)
    t0 = datetime(2026, 12, 9, 12, 0, 0)
    orders = [
        Order(1, restaurant=r1, order_date=t0, delivered_at=t0 + timedelta(minutes=20), status="Delivered", total_amount=240.0, allow_empty=True),
        Order(2, restaurant=r1, order_date=t0, delivered_at=t0 + timedelta(minutes=40), status="Delivered", total_amount=160.0, allow_empty=True),
        Order(3, restaurant=r2, order_date=t0, status="Placed", total_amount=500.0, allow_empty=True),
    ]

    busiest = reporter.get_busiest_restaurants(orders, top_n=2)
    assert busiest[0]["restaurant_id"] == 1
    assert busiest[0]["order_count"] == 2

    revenue = reporter.get_revenue_by_restaurant(orders)
    assert revenue[1] == 400.0
    assert revenue[2] == 500.0

    avg_times = reporter.get_average_delivery_time_by_restaurant(orders)
    assert avg_times[1] == 30.0
    assert avg_times[2] is None  # No delivered orders -> no ZeroDivisionError
