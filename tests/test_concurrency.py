"""Unit tests for Sprint 3 concurrency scenarios using ThreadPoolExecutor."""

from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider
from entity.value_objects import Coordinate
from dao.dispatch_service import DispatchService


def test_parallel_rider_matching_selects_nearest_available_rider():
    dispatch = DispatchService()
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    restaurant = Restaurant(
        1, "Spice Garden", "South Indian", "Chennai", 10,
        location=Coordinate(12.9716, 77.5946),
    )
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    order = Order(1, customer, restaurant, [OrderItem(menu_item=dosa, quantity=1)])

    near_rider = Rider(
        1, "Amit", "Verma", "9811112222", "Bike", "Available",
        location=Coordinate(12.9720, 77.5950),
    )
    far_rider = Rider(
        2, "Kiran", "Rao", "9822223333", "Scooter", "Available",
        location=Coordinate(13.0500, 77.7000),
    )
    busy_rider = Rider(
        3, "Ravi", "Kumar", "9833334444", "Bike", "Busy",
        location=Coordinate(12.9716, 77.5946),
    )

    result = dispatch.parallel_rider_matching(
        order, [far_rider, busy_rider, near_rider], simulated_io_delay=0.01
    )
    assert result["selected_rider"] is near_rider
    assert order.rider is near_rider
    assert near_rider.status == "Busy"
    assert result["started_at"] <= result["completed_at"]


def test_multi_restaurant_order_fan_out_handles_success_and_failure():
    dispatch = DispatchService()
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    r1 = Restaurant(1, "Spice Garden", "South Indian", "Chennai", capacity_per_hour=5)
    r_full = Restaurant(
        2, "Biryani House", "North Indian", "Hyderabad", capacity_per_hour=1, current_queue_size=1
    )
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    biryani = MenuItem(5, 2, "Chicken Biryani", 220.0)

    o1 = Order(101, customer, r1, [OrderItem(menu_item=dosa, quantity=2)])
    o2 = Order(102, customer, r_full, [OrderItem(menu_item=biryani, quantity=1)])

    result = dispatch.fan_out_multi_restaurant_orders([o1, o2], simulated_io_delay=0.01)
    assert len(result["succeeded"]) == 1
    assert len(result["failed"]) == 1
    assert result["succeeded"][0].order_id == 101
    assert result["failed"][0][0] == 2


def test_delivery_eta_recalculation_and_dashboard_load():
    dispatch = DispatchService()
    r1 = Restaurant(1, "Spice Garden", "South Indian", "Chennai", capacity_per_hour=10, current_queue_size=2)
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)

    active_order = Order(
        1, restaurant=r1, items=[OrderItem(menu_item=dosa, quantity=2)], status="Preparing"
    )
    delivered_order = Order(
        2, restaurant=r1, items=[OrderItem(menu_item=dosa, quantity=1)], status="Delivered"
    )

    eta_result = dispatch.recalculate_delivery_etas(
        [active_order, delivered_order], simulated_io_delay=0.01
    )
    assert 1 in eta_result["updated_etas"]
    assert 2 not in eta_result["updated_etas"]
    assert active_order.estimated_minutes is not None

    riders = [
        Rider(1, "Amit", "Verma", "9811112222", "Bike", "Available"),
        Rider(2, "Ravi", "Kumar", "9822223333", "Scooter", "Busy"),
    ]
    dashboard = dispatch.load_dashboard(
        [active_order, delivered_order], riders, restaurant_id=1, simulated_io_delay=0.01
    )
    assert dashboard["active_queue_count"] == 1
    assert dashboard["available_riders"] == 1
    assert dashboard["busy_riders"] == 1
    assert dashboard["revenue"] == 240.0
