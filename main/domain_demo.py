"""Sprint 2 standalone OOP domain demonstration (no database required)."""

from typing import List

from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.person import Person
from entity.restaurant import Restaurant
from entity.rider import Rider
from entity.value_objects import Coordinate
from exception.custom_exceptions import (
    EmptyOrderError,
    InvalidMenuItemError,
    RestaurantAtCapacityError,
    RiderUnavailableError,
)


def run_domain_demo() -> None:
    """Execute the Sprint 2 domain model demonstration without database connectivity."""
    print("\n" + "=" * 65)
    print("   FOODEXPRESS - SPRINT 2 OOP DOMAIN DEMONSTRATION (NO DB)")
    print("=" * 65)

    # 1. Create domain objects using constructors, encapsulation & composition
    customer = Customer(
        customer_id=1,
        first_name="Rahul",
        last_name="Sharma",
        phone="9876543210",
        address="14 MG Road, New Delhi",
        location=Coordinate(28.6139, 77.2090),
    )

    rider_available = Rider(
        rider_id=1,
        first_name="Amit",
        last_name="Verma",
        phone="9811112222",
        vehicle_type="Bike",
        status="Available",
        location=Coordinate(28.6180, 77.2120),
    )
    rider_busy = Rider(
        rider_id=2,
        first_name="Ravi",
        last_name="Kumar",
        phone="9822223333",
        vehicle_type="Scooter",
        status="Busy",
        location=Coordinate(28.6250, 77.2200),
    )

    dosa = MenuItem(item_id=1, restaurant_id=1, item_name="Masala Dosa", price=80.00)
    coffee = MenuItem(item_id=4, restaurant_id=1, item_name="Filter Coffee", price=40.00)
    other_item = MenuItem(item_id=5, restaurant_id=2, item_name="Chicken Biryani", price=220.00)

    restaurant = Restaurant(
        restaurant_id=1,
        name="Spice Garden",
        cuisine="South Indian",
        city="Chennai",
        capacity_per_hour=2,
        menu=[dosa, coffee],
        current_queue_size=1,
        location=Coordinate(28.6150, 77.2100),
    )

    print("\n[1] Inheritance & Runtime Polymorphism (shared Person list):")
    participants: List[Person] = [customer, rider_available, rider_busy]
    for participant in participants:
        # No isinstance branching — polymorphic dispatch via overridden methods
        print(f"  - {participant.get_role_summary()}")
        print(f"    Activity: {participant.describe_activity()}")

    print("\n[2] MenuItem Price Update & Order Composition / Total Calculation:")
    print(f"  Original price of {dosa.item_name}: Rs. {dosa.price:.2f}")
    dosa.update_price(90.00)
    print(f"  Updated price of {dosa.item_name}:  Rs. {dosa.price:.2f}")

    order_items = [
        OrderItem(order_item_id=1, menu_item=dosa, quantity=2),
        OrderItem(order_item_id=2, menu_item=coffee, quantity=3),
    ]
    order = Order(order_id=101, customer=customer, restaurant=restaurant, items=order_items)
    customer.place_order(order)
    restaurant.accept_order(order)
    print(f"  Placed {order}")
    print(f"  Calculated Total: Rs. {order.calculate_total():.2f}")
    print(f"  Restaurant Queue: {restaurant.current_queue_size}/{restaurant.capacity_per_hour}")

    print("\n[3] Rider Assignment & Delivery Completion:")
    order.assign_rider(rider_available)
    print(f"  Assigned Rider: {rider_available.get_full_name()} -> Status: {rider_available.status}")
    rider_available.complete_delivery()
    print(
        f"  After complete_delivery(): Order Status={order.status}, "
        f"Rider Status={rider_available.status}"
    )

    print("\n[4] Validation & Business Rule Failures:")
    # a) Blank phone
    try:
        Customer(customer_id=99, first_name="Test", last_name="User", phone="   ")
    except ValueError as exc:
        print(f"  [Caught ValueError - Blank Phone] {exc}")

    # b) Negative menu item price
    try:
        dosa.update_price(-15.0)
    except ValueError as exc:
        print(f"  [Caught ValueError - Negative Price] {exc}")

    # c) Zero quantity
    try:
        OrderItem(menu_item=dosa, quantity=0)
    except ValueError as exc:
        print(f"  [Caught ValueError - Invalid Quantity] {exc}")

    # d) Empty order
    try:
        Order(order_id=102, customer=customer, restaurant=restaurant, items=[])
    except EmptyOrderError as exc:
        print(f"  [Caught EmptyOrderError] {exc}")

    # e) Restaurant at capacity
    try:
        second_order = Order(
            order_id=103,
            customer=customer,
            restaurant=restaurant,
            items=[OrderItem(menu_item=coffee, quantity=1)],
        )
        restaurant.accept_order(second_order)
    except RestaurantAtCapacityError as exc:
        print(f"  [Caught RestaurantAtCapacityError] {exc}")

    # f) Assigning BUSY rider
    try:
        order.assign_rider(rider_busy)
    except RiderUnavailableError as exc:
        print(f"  [Caught RiderUnavailableError] {exc}")

    # g) Cross-restaurant menu item
    try:
        restaurant_open = Restaurant(
            restaurant_id=1, name="Spice Garden", capacity_per_hour=5, current_queue_size=0
        )
        bad_order = Order(
            order_id=104,
            customer=customer,
            restaurant=restaurant_open,
            items=[OrderItem(menu_item=other_item, quantity=1)],
        )
        restaurant_open.accept_order(bad_order)
    except InvalidMenuItemError as exc:
        print(f"  [Caught InvalidMenuItemError] {exc}")

    print("\n" + "=" * 65)
    print("   SPRINT 2 DOMAIN DEMO COMPLETED SUCCESSFULLY")
    print("=" * 65 + "\n")


if __name__ == "__main__":
    run_domain_demo()
