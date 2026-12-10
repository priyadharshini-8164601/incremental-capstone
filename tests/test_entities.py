"""Unit tests for Sprint 2 OOP entities, encapsulation, polymorphism, and business rules."""

import pytest

from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.person import OrderParticipant, Person
from entity.restaurant import Restaurant
from entity.rider import Rider
from entity.value_objects import Coordinate
from exception.custom_exceptions import (
    EmptyOrderError,
    InvalidMenuItemError,
    RestaurantAtCapacityError,
    RiderUnavailableError,
)


def test_person_is_abstract_and_cannot_be_instantiated():
    with pytest.raises(TypeError):
        Person("First", "Last", "9876543210")  # type: ignore[abstract]


def test_default_and_parameterized_constructors():
    default_customer = Customer()
    default_customer.first_name = "Priya"
    default_customer.last_name = "Patel"
    default_customer.phone = "9823456789"
    assert default_customer.get_full_name() == "Priya Patel"

    param_customer = Customer(1, "Rahul", "Sharma", "9876543210", "14 MG Road")
    assert param_customer.customer_id == 1
    assert param_customer.get_full_name() == "Rahul Sharma"
    assert param_customer.address == "14 MG Road"


@pytest.mark.parametrize("blank_phone", ["", "   ", "\t\n"])
def test_person_phone_cannot_be_blank(blank_phone: str):
    with pytest.raises(ValueError, match="Phone number must not be blank"):
        Customer(1, "Rahul", "Sharma", blank_phone, "Delhi")


def test_runtime_polymorphism_without_type_branching():
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    rider = Rider(1, "Amit", "Verma", "9811112222", "Bike", "Available")
    participants: list[OrderParticipant] = [customer, rider]

    summaries = [p.get_role_summary() for p in participants]
    assert "Customer #1: Rahul Sharma" in summaries[0]
    assert "Rider #1: Amit Verma" in summaries[1]


def test_menuitem_price_validation_and_update():
    item = MenuItem(1, 1, "Masala Dosa", 80.0)
    item.update_price(95.5)
    assert item.price == 95.5

    with pytest.raises(ValueError, match="non-negative"):
        item.update_price(-1.0)


@pytest.mark.parametrize("invalid_qty", [0, -1, -10])
def test_order_item_quantity_must_be_positive(invalid_qty: int):
    item = MenuItem(1, 1, "Masala Dosa", 80.0)
    with pytest.raises(ValueError, match="greater than zero"):
        OrderItem(menu_item=item, quantity=invalid_qty)


def test_order_total_and_composition():
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    restaurant = Restaurant(1, "Spice Garden", "South Indian", "Chennai", 10)
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    coffee = MenuItem(2, 1, "Filter Coffee", 40.0)
    order = Order(
        order_id=10,
        customer=customer,
        restaurant=restaurant,
        items=[OrderItem(menu_item=dosa, quantity=2), OrderItem(menu_item=coffee, quantity=3)],
    )
    assert order.calculate_total() == 280.0
    customer.place_order(order)
    assert len(customer.order_history) == 1


def test_empty_order_raises_empty_order_error():
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    restaurant = Restaurant(1, "Spice Garden", "South Indian", "Chennai", 10)
    with pytest.raises(EmptyOrderError, match="at least one item"):
        Order(order_id=1, customer=customer, restaurant=restaurant, items=[])


def test_rider_accept_order_and_busy_rejection():
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    restaurant = Restaurant(1, "Spice Garden", "South Indian", "Chennai", 10)
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    order1 = Order(1, customer, restaurant, [OrderItem(menu_item=dosa, quantity=1)])
    order2 = Order(2, customer, restaurant, [OrderItem(menu_item=dosa, quantity=1)])

    rider = Rider(1, "Amit", "Verma", "9811112222", "Bike", "Available")
    order1.assign_rider(rider)
    assert rider.status == "Busy"
    assert order1.rider is rider

    with pytest.raises(RiderUnavailableError, match="BUSY"):
        order2.assign_rider(rider)

    completed = rider.complete_delivery()
    assert completed is order1
    assert order1.status == "Delivered"
    assert rider.status == "Available"


def test_restaurant_capacity_and_menu_ownership():
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    restaurant = Restaurant(1, "Spice Garden", "South Indian", "Chennai", capacity_per_hour=1)
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    foreign_item = MenuItem(5, 2, "Chicken Biryani", 220.0)

    order1 = Order(1, customer, restaurant, [OrderItem(menu_item=dosa, quantity=1)])
    restaurant.accept_order(order1)
    assert restaurant.is_at_capacity() is True

    order2 = Order(2, customer, restaurant, [OrderItem(menu_item=dosa, quantity=1)])
    with pytest.raises(RestaurantAtCapacityError, match="capacity"):
        restaurant.accept_order(order2)

    open_restaurant = Restaurant(1, "Spice Garden", "South Indian", "Chennai", capacity_per_hour=5)
    bad_order = Order(3, customer, open_restaurant, [OrderItem(menu_item=foreign_item, quantity=1)])
    with pytest.raises(InvalidMenuItemError, match="does not belong"):
        open_restaurant.accept_order(bad_order)


def test_coordinate_value_object_immutability_and_distance():
    c1 = Coordinate(28.6139, 77.2090)
    c2 = Coordinate(28.6180, 77.2120)
    assert c1.distance_to(c2) > 0
    with pytest.raises(Exception):
        c1.latitude = 10.0  # type: ignore[misc]
