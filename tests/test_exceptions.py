"""Unit tests for all 7 custom FoodExpress exceptions (valid and invalid paths)."""

from datetime import datetime, timedelta
import pytest

from dao.delivery_monitor_service import DeliveryMonitorService
from dao.dispatch_service import DispatchService
from dao.menu_item_service import InMemoryMenuItemService
from dao.order_service import InMemoryOrderService
from dao.payment_service import PaymentService
from dao.restaurant_service import InMemoryRestaurantService
from dao.rider_service import InMemoryRiderService
from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider
from exception.custom_exceptions import (
    DeliveryTimeoutError,
    EmptyOrderError,
    InvalidMenuItemError,
    OrderNotFoundError,
    PaymentDeclinedError,
    RestaurantAtCapacityError,
    RiderUnavailableError,
)


def _build_fixture():
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    r1 = Restaurant(1, "Spice Garden", "South Indian", "Chennai", capacity_per_hour=2)
    r2 = Restaurant(2, "Biryani House", "North Indian", "Hyderabad", capacity_per_hour=2)
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    biryani = MenuItem(5, 2, "Chicken Biryani", 220.0)
    rider_avail = Rider(1, "Amit", "Verma", "9811112222", "Bike", "Available")
    rider_busy = Rider(2, "Ravi", "Kumar", "9822223333", "Scooter", "Busy")

    rest_svc = InMemoryRestaurantService([r1, r2])
    menu_svc = InMemoryMenuItemService([dosa, biryani])
    rider_svc = InMemoryRiderService([rider_avail, rider_busy])
    order_svc = InMemoryOrderService(
        restaurant_service=rest_svc,
        menu_item_service=menu_svc,
        rider_service=rider_svc,
    )
    return customer, r1, r2, dosa, biryani, rider_avail, rider_busy, order_svc


def test_tc01_empty_order_error_and_valid_path():
    customer, r1, _, dosa, _, _, _, order_svc = _build_fixture()
    with pytest.raises(EmptyOrderError) as exc_info:
        Order(order_id=1, customer=customer, restaurant=r1, items=[])
    assert "at least one item" in str(exc_info.value)

    valid_order = Order(
        order_id=1, customer=customer, restaurant=r1, items=[OrderItem(menu_item=dosa, quantity=1)]
    )
    saved = order_svc.place_order(valid_order)
    assert saved.total_amount == 80.0


def test_tc02_restaurant_at_capacity_error_and_valid_path():
    customer, r1, _, dosa, _, _, _, order_svc = _build_fixture()
    r1.current_queue_size = 1
    o1 = Order(1, customer, r1, [OrderItem(menu_item=dosa, quantity=1)])
    order_svc.place_order(o1)
    assert r1.is_at_capacity() is True

    o2 = Order(2, customer, r1, [OrderItem(menu_item=dosa, quantity=1)])
    with pytest.raises(RestaurantAtCapacityError, match="at capacity"):
        order_svc.place_order(o2)


def test_tc03_rider_unavailable_error_and_retry():
    customer, r1, _, dosa, _, rider_avail, rider_busy, _ = _build_fixture()
    dispatch = DispatchService()
    order = Order(1, customer, r1, [OrderItem(menu_item=dosa, quantity=1)])

    with pytest.raises(RiderUnavailableError, match="BUSY"):
        dispatch.assign_rider(order, rider_busy)

    assigned = dispatch.assign_best_available_rider(order, [rider_busy, rider_avail])
    assert assigned is rider_avail
    assert rider_avail.status == "Busy"


def test_tc04_invalid_menu_item_error_and_valid_path():
    customer, r1, _, dosa, biryani, _, _, order_svc = _build_fixture()
    bad_order = Order(1, customer, r1, [OrderItem(menu_item=biryani, quantity=1)])
    with pytest.raises(InvalidMenuItemError, match="belongs to restaurant"):
        order_svc.place_order(bad_order)

    good_order = Order(2, customer, r1, [OrderItem(menu_item=dosa, quantity=2)])
    saved = order_svc.place_order(good_order)
    assert saved.total_amount == 160.0


def test_tc05_payment_declined_error_and_valid_path():
    customer, r1, _, dosa, _, _, _, order_svc = _build_fixture()
    order = Order(1, customer, r1, [OrderItem(menu_item=dosa, quantity=1)])
    with pytest.raises(PaymentDeclinedError, match="PendingPayment"):
        order_svc.place_order(order, payment_authorized=False)
    assert order.status == "PendingPayment"

    payment_svc = PaymentService()
    r1.current_queue_size = 0
    receipt = payment_svc.charge(order, 80.0, payment_authorized=True, card_last4="9988")
    assert receipt["status"] == "Authorized"


@pytest.mark.parametrize("elapsed_minutes,should_timeout", [(10, False), (45, False), (46, True), (90, True)])
def test_tc06_delivery_timeout_error_boundary(elapsed_minutes: int, should_timeout: bool):
    monitor = DeliveryMonitorService(max_delivery_minutes=45.0)
    now = datetime(2026, 12, 9, 12, 0, 0)
    order = Order(
        order_id=50,
        order_date=now - timedelta(minutes=elapsed_minutes),
        status="Preparing",
        allow_empty=True,
    )
    if should_timeout:
        with pytest.raises(DeliveryTimeoutError, match="exceeded delivery window"):
            monitor.check_timeouts([order], now=now)
    else:
        assert monitor.check_timeouts([order], now=now) == []


def test_tc07_order_not_found_error_and_valid_lookup():
    customer, r1, _, dosa, _, _, _, order_svc = _build_fixture()
    with pytest.raises(OrderNotFoundError) as exc_info:
        order_svc.get_order_by_id(9999)
    assert str(exc_info.value) == "Order with ID 9999 was not found."

    placed = order_svc.place_order(Order(10, customer, r1, [OrderItem(menu_item=dosa, quantity=1)]))
    found = order_svc.get_order_by_id(placed.order_id or 10)
    assert found.order_id == placed.order_id
