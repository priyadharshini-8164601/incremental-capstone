"""Live SQL Server integration tests against FoodExpressDB (opt-in via RUN_DB_INTEGRATION=1)."""

import os
import pytest

from dao.customer_service import CustomerService
from dao.menu_item_service import MenuItemService
from dao.order_item_service import OrderItemService
from dao.order_service import OrderService
from dao.report_generator import ReportGenerator
from dao.restaurant_service import RestaurantService
from dao.rider_service import RiderService
from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider
from exception.custom_exceptions import (
    InvalidMenuItemError,
    OrderNotFoundError,
    PaymentDeclinedError,
    RiderUnavailableError,
)
from util.db_connection import DBConnection


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_DB_INTEGRATION") != "1",
        reason="Set RUN_DB_INTEGRATION=1 to run live SQL Server integration tests.",
    ),
]


def test_live_crud_and_domain_workflow_preserves_sprint1_data():
    customer_svc = CustomerService()
    restaurant_svc = RestaurantService()
    menu_svc = MenuItemService()
    rider_svc = RiderService()
    order_svc = OrderService()
    order_item_svc = OrderItemService()

    created_order_id = None
    created_item_id = None
    created_rider_id = None
    created_rest_id = None
    created_cust_id = None

    try:
        # 1. Verify Sprint 1 baseline counts
        assert len(customer_svc.get_all_customers()) >= 10
        assert len(restaurant_svc.get_all_restaurants()) >= 10
        assert len(rider_svc.get_all_riders()) >= 10
        assert len(menu_svc.get_all_menu_items()) >= 40
        assert len(order_svc.get_all_orders()) >= 10
        assert len(order_item_svc.get_all_order_items()) >= 200

        # 2. Customer CRUD
        cust = customer_svc.add_customer(
            Customer(
                first_name="INT_Test",
                last_name="Customer",
                phone="9090909091",
                address="99 Test Blvd",
            )
        )
        created_cust_id = cust.customer_id
        assert created_cust_id is not None
        cust.address = "100 Updated Blvd"
        customer_svc.update_customer(cust)
        assert customer_svc.get_customer_by_id(created_cust_id).address == "100 Updated Blvd"

        # 3. Restaurant CRUD
        rest = restaurant_svc.add_restaurant(
            Restaurant(name="INT_Test_Kitchen", cuisine="Fusion", city="Chennai", capacity_per_hour=5)
        )
        created_rest_id = rest.restaurant_id
        assert created_rest_id is not None
        rest.city = "Bangalore"
        restaurant_svc.update_restaurant(rest)
        assert restaurant_svc.get_restaurant_by_id(created_rest_id).city == "Bangalore"

        # 4. MenuItem CRUD + Price update
        item = menu_svc.add_menu_item(
            MenuItem(restaurant_id=created_rest_id, item_name="INT_Test_Bowl", price=125.0)
        )
        created_item_id = item.item_id
        assert created_item_id is not None
        menu_svc.update_price(created_item_id, 150.0)
        assert menu_svc.get_menu_item_by_id(created_item_id).price == 150.0

        # 5. Rider CRUD
        rider = rider_svc.add_rider(
            Rider(first_name="INT_Test", last_name="Rider", vehicle_type="Bike", status="Available")
        )
        created_rider_id = rider.rider_id
        assert created_rider_id is not None

        # 6. Place Order (transactional Order + OrderItem + Rider Busy)
        new_order = Order(
            customer_id=created_cust_id,
            restaurant_id=created_rest_id,
            rider_id=created_rider_id,
            items=[OrderItem(menu_item=item, quantity=2)],
        )
        saved_order = order_svc.place_order(new_order, payment_authorized=True)
        created_order_id = saved_order.order_id
        assert created_order_id is not None
        assert saved_order.total_amount == 300.0
        assert rider_svc.get_rider_by_id(created_rider_id).status == "Busy"

        # 7. OrderItem CRUD (add & update line item on created order)
        extra_oi = order_item_svc.add_order_item(
            OrderItem(order_id=created_order_id, item_id=created_item_id, quantity=1)
        )
        assert extra_oi.order_item_id is not None
        extra_oi.quantity = 3
        order_item_svc.update_order_item(extra_oi)
        assert order_item_svc.get_order_item_by_id(extra_oi.order_item_id).quantity == 3
        assert order_item_svc.delete_order_item(extra_oi.order_item_id) is True

        # 8. Mark delivered & verify rider becomes Available again
        delivered = order_svc.mark_delivered(created_order_id)
        assert delivered.status == "Delivered"
        assert rider_svc.get_rider_by_id(created_rider_id).status == "Available"

        # 9. Verify custom exceptions against live DB
        with pytest.raises(OrderNotFoundError):
            order_svc.get_order_by_id(999999)

        with pytest.raises(PaymentDeclinedError):
            order_svc.place_order(
                Order(
                    customer_id=created_cust_id,
                    restaurant_id=created_rest_id,
                    rider_id=created_rider_id,
                    items=[OrderItem(menu_item=item, quantity=1)],
                ),
                payment_authorized=False,
            )

        with pytest.raises(InvalidMenuItemError):
            foreign_item = menu_svc.get_menu_item_by_id(1)  # belongs to Restaurant 1
            order_svc.add_order(
                Order(
                    customer_id=created_cust_id,
                    restaurant_id=created_rest_id,
                    rider_id=created_rider_id,
                    items=[OrderItem(menu_item=foreign_item, quantity=1)],
                )
            )

        # Busy rider check (Rider 2 in Sprint 1 sample data is 'Busy')
        busy_rider = rider_svc.get_rider_by_id(2)
        if busy_rider and busy_rider.status.upper() == "BUSY":
            with pytest.raises(RiderUnavailableError):
                order_svc.assign_rider(created_order_id, 2)

        # 10. Verify ReportGenerator against live DB data
        reporter = ReportGenerator()
        assert len(reporter.get_top_selling_items(order_item_svc.get_all_order_items(), top_n=5)) == 5
        assert len(reporter.get_busiest_restaurants(order_svc.get_all_orders(), top_n=5)) == 5
        assert len(reporter.get_revenue_by_restaurant(order_svc.get_all_orders())) >= 10
    finally:
        # Clean up strictly the test rows created in reverse FK order
        if created_order_id is not None:
            order_svc.delete_order(created_order_id)
        if created_item_id is not None:
            menu_svc.delete_menu_item(created_item_id)
        if created_rider_id is not None:
            rider_svc.delete_rider(created_rider_id)
        if created_rest_id is not None:
            restaurant_svc.delete_restaurant(created_rest_id)
        if created_cust_id is not None:
            customer_svc.delete_customer(created_cust_id)
        DBConnection.close_connection()
