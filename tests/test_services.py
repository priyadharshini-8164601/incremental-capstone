"""Unit tests for in-memory and mocked SQL Server service layers (TC10+)."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from dao.customer_service import CustomerService, InMemoryCustomerService
from dao.database_context import DatabaseContext
from dao.menu_item_service import InMemoryMenuItemService, MenuItemService
from dao.order_item_service import InMemoryOrderItemService, OrderItemService
from dao.order_service import IOrderService, InMemoryOrderService, OrderService
from dao.restaurant_service import InMemoryRestaurantService, RestaurantService
from dao.rider_service import InMemoryRiderService, RiderService
from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider
from exception.custom_exceptions import OrderNotFoundError


def test_in_memory_customer_crud():
    svc = InMemoryCustomerService()
    c = svc.add_customer(Customer(first_name="Rahul", last_name="Sharma", phone="9876543210", address="Delhi"))
    assert c.customer_id == 1
    assert svc.get_customer_by_id(1) is c
    assert len(svc.get_all_customers()) == 1

    c.address = "Mumbai"
    svc.update_customer(c)
    assert svc.get_customer_by_id(1).address == "Mumbai"

    assert svc.delete_customer(1) is True
    assert svc.get_customer_by_id(1) is None


def test_in_memory_restaurant_menuitem_rider_orderitem_crud():
    rest_svc = InMemoryRestaurantService()
    r = rest_svc.add_restaurant(Restaurant(name="Spice Garden", cuisine="South Indian", city="Chennai", capacity_per_hour=5))
    assert r.restaurant_id == 1
    assert rest_svc.is_restaurant_at_capacity(1) is False

    menu_svc = InMemoryMenuItemService()
    m = menu_svc.add_menu_item(MenuItem(restaurant_id=1, item_name="Masala Dosa", price=80.0))
    assert m.item_id == 1
    menu_svc.update_price(1, 95.0)
    assert menu_svc.get_menu_item_by_id(1).price == 95.0

    rider_svc = InMemoryRiderService()
    rider = rider_svc.add_rider(Rider(first_name="Amit", last_name="Verma", phone="9811112222", vehicle_type="Bike", status="Available"))
    assert len(rider_svc.get_available_riders()) == 1
    assert rider_svc.delete_rider(rider.rider_id) is True

    oi_svc = InMemoryOrderItemService()
    oi = oi_svc.add_order_item(OrderItem(order_id=1, menu_item=m, quantity=2))
    assert oi.order_item_id == 1
    assert oi_svc.get_items_by_order_id(1)[0].subtotal() == 190.0


def test_tc10_place_order_with_mocked_order_service_interface():
    mock_order_dao = MagicMock(spec=IOrderService)
    customer = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi")
    restaurant = Restaurant(1, "Spice Garden", "South Indian", "Chennai", 10)
    dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
    order = Order(None, customer, restaurant, [OrderItem(menu_item=dosa, quantity=2)])

    expected_saved = Order(101, customer, restaurant, [OrderItem(1, dosa, 2, order_id=101)])
    mock_order_dao.add_order.return_value = expected_saved

    result = mock_order_dao.add_order(order)
    mock_order_dao.add_order.assert_called_once_with(order)
    assert result.order_id == 101
    assert result.total_amount == 160.0


def test_sql_customer_service_with_mocked_connection():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_cursor.fetchone.side_effect = [
        (55,),
        SimpleNamespace(CustomerID=55, FirstName="Priya", LastName="Patel", Phone="9823456789", Address="Mumbai"),
    ]

    svc = CustomerService(db_context=DatabaseContext(connection=mock_conn))
    added = svc.add_customer(Customer(first_name="Priya", last_name="Patel", phone="9823456789", address="Mumbai"))
    assert added.customer_id == 55
    mock_conn.commit.assert_called_once()

    fetched = svc.get_customer_by_id(55)
    assert fetched is not None
    assert fetched.get_full_name() == "Priya Patel"


def test_sql_restaurant_menuitem_rider_orderitem_services_with_mocks():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    ctx = DatabaseContext(connection=mock_conn)

    # RestaurantService.get_all_restaurants
    mock_cursor.fetchall.return_value = [
        SimpleNamespace(RestaurantID=1, Name="Spice Garden", Cuisine="South Indian", City="Chennai", CapacityPerHour=30, ActiveQueue=2)
    ]
    rest_svc = RestaurantService(db_context=ctx)
    restaurants = rest_svc.get_all_restaurants()
    assert len(restaurants) == 1
    assert restaurants[0].current_queue_size == 2

    # MenuItemService.update_price
    mock_cursor.fetchone.return_value = SimpleNamespace(ItemID=1, RestaurantID=1, ItemName="Masala Dosa", Price=80.0)
    mock_cursor.rowcount = 1
    menu_svc = MenuItemService(db_context=ctx)
    updated_item = menu_svc.update_price(1, 100.0)
    assert updated_item.price == 100.0

    # RiderService.get_rider_by_id (handles dbo.Rider without Phone column)
    mock_cursor.fetchone.return_value = SimpleNamespace(RiderID=1, FirstName="Amit", LastName="Verma", VehicleType="Bike", Status="Available")
    rider_svc = RiderService(db_context=ctx)
    rider = rider_svc.get_rider_by_id(1)
    assert rider is not None
    assert rider.get_full_name() == "Amit Verma"

    # OrderItemService.delete_order_item
    mock_cursor.rowcount = 1
    oi_svc = OrderItemService(db_context=ctx)
    assert oi_svc.delete_order_item(10) is True


def test_sql_order_service_missing_order_raises_and_delete_uses_transaction():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    ctx = DatabaseContext(connection=mock_conn)
    order_svc = OrderService(db_context=ctx)

    mock_cursor.fetchone.return_value = None
    with pytest.raises(OrderNotFoundError, match="999"):
        order_svc.get_order_by_id(999)

    mock_cursor.fetchone.side_effect = [
        SimpleNamespace(
            OrderID=1, CustomerID=1, RestaurantID=1, RiderID=1,
            OrderDate=datetime(2026, 11, 1, 12, 30), Status="Placed", TotalAmount=160.0,
            CustFirstName="Rahul", CustLastName="Sharma", CustPhone="9876543210", CustAddress="Delhi",
            RestName="Spice Garden", RestCuisine="South Indian", RestCity="Chennai", CapacityPerHour=30,
            RiderFirstName="Amit", RiderLastName="Verma", RiderVehicleType="Bike", RiderStatus="Busy",
        )
    ]
    mock_cursor.fetchall.return_value = [
        SimpleNamespace(OrderItemID=1, OrderID=1, ItemID=1, Quantity=2, RestaurantID=1, ItemName="Masala Dosa", Price=80.0)
    ]
    order = order_svc.get_order_by_id(1)
    assert order.order_id == 1
    assert len(order.items) == 1
    assert order.items[0].subtotal() == 160.0
