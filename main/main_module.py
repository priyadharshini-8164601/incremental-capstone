"""Menu-driven console application (MainModule) for the FoodExpress platform."""

from datetime import datetime, timedelta
from typing import Callable, Optional

from dao.customer_service import CustomerService, ICustomerService
from dao.delivery_monitor_service import DeliveryMonitorService
from dao.dispatch_service import DispatchService
from dao.menu_item_service import IMenuItemService, MenuItemService
from dao.order_item_service import IOrderItemService, OrderItemService
from dao.order_service import IOrderService, OrderService
from dao.report_generator import ReportGenerator
from dao.restaurant_service import IRestaurantService, RestaurantService
from dao.rider_service import IRiderService, RiderService
from entity.customer import Customer
from entity.menu_item import MenuItem
from entity.order import Order
from entity.order_item import OrderItem
from entity.restaurant import Restaurant
from entity.rider import Rider
from entity.value_objects import Coordinate
from exception.custom_exceptions import (
    DeliveryTimeoutError,
    EmptyOrderError,
    InvalidMenuItemError,
    OrderNotFoundError,
    PaymentDeclinedError,
    RestaurantAtCapacityError,
    RiderUnavailableError,
)
from main.domain_demo import run_domain_demo
from util.db_connection import DBConnection


class MainModule:
    """Console application controller coordinating services, reports, and concurrency demos."""

    def __init__(
        self,
        customer_service: Optional[ICustomerService] = None,
        restaurant_service: Optional[IRestaurantService] = None,
        menu_item_service: Optional[IMenuItemService] = None,
        rider_service: Optional[IRiderService] = None,
        order_service: Optional[IOrderService] = None,
        order_item_service: Optional[IOrderItemService] = None,
        report_generator: Optional[ReportGenerator] = None,
        dispatch_service: Optional[DispatchService] = None,
        delivery_monitor: Optional[DeliveryMonitorService] = None,
    ) -> None:
        self._customer_service = customer_service
        self._restaurant_service = restaurant_service
        self._menu_item_service = menu_item_service
        self._rider_service = rider_service
        self._order_service = order_service
        self._order_item_service = order_item_service
        self._report_generator = report_generator or ReportGenerator()
        self._dispatch_service = dispatch_service or DispatchService()
        self._delivery_monitor = delivery_monitor or DeliveryMonitorService()

    # Lazy service initialization ensures DB connection errors are caught cleanly inside the menu
    def _customers(self) -> ICustomerService:
        if self._customer_service is None:
            self._customer_service = CustomerService()
        return self._customer_service

    def _restaurants(self) -> IRestaurantService:
        if self._restaurant_service is None:
            self._restaurant_service = RestaurantService()
        return self._restaurant_service

    def _menu_items(self) -> IMenuItemService:
        if self._menu_item_service is None:
            self._menu_item_service = MenuItemService()
        return self._menu_item_service

    def _riders(self) -> IRiderService:
        if self._rider_service is None:
            self._rider_service = RiderService()
        return self._rider_service

    def _orders(self) -> IOrderService:
        if self._order_service is None:
            self._order_service = OrderService()
        return self._order_service

    def _order_items(self) -> IOrderItemService:
        if self._order_item_service is None:
            self._order_item_service = OrderItemService()
        return self._order_item_service

    # ------------------------------------------------------------------
    # Input validation helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _prompt_non_blank(label: str) -> str:
        while True:
            value = input(f"{label}: ").strip()
            if value:
                return value
            print("  [Input Error] This field is mandatory and cannot be blank.")

    @staticmethod
    def _prompt_optional(label: str, default: str = "") -> str:
        suffix = f" [{default}]" if default else ""
        value = input(f"{label}{suffix}: ").strip()
        return value if value else default

    @staticmethod
    def _prompt_int(label: str, min_value: Optional[int] = None) -> int:
        while True:
            raw = input(f"{label}: ").strip()
            try:
                parsed = int(raw)
                if min_value is not None and parsed < min_value:
                    print(f"  [Input Error] Value must be >= {min_value}.")
                    continue
                return parsed
            except ValueError:
                print("  [Input Error] Please enter a valid integer.")

    @staticmethod
    def _prompt_float(label: str, min_value: Optional[float] = None) -> float:
        while True:
            raw = input(f"{label}: ").strip()
            try:
                parsed = float(raw)
                if min_value is not None and parsed < min_value:
                    print(f"  [Input Error] Value must be >= {min_value}.")
                    continue
                return parsed
            except ValueError:
                print("  [Input Error] Please enter a valid decimal number.")

    @staticmethod
    def _execute_safely(action: Callable[[], None]) -> None:
        """Centralized exception handler ensuring console execution never crashes."""
        try:
            action()
        except (
            EmptyOrderError,
            RestaurantAtCapacityError,
            RiderUnavailableError,
            InvalidMenuItemError,
            OrderNotFoundError,
            PaymentDeclinedError,
            DeliveryTimeoutError,
        ) as domain_exc:
            print(f"\n  [Business Rule / Domain Error] {domain_exc}")
        except ValueError as val_exc:
            print(f"\n  [Validation Error] {val_exc}")
        except ConnectionError as conn_exc:
            print(f"\n  [Database Connection Error] {conn_exc}")
        except Exception as exc:
            print(f"\n  [Unexpected Error] {exc}")

    # ------------------------------------------------------------------
    # Generic CRUD submenu loop
    # ------------------------------------------------------------------
    def _run_crud_menu(
        self,
        title: str,
        on_get_by_id: Callable[[], None],
        on_get_all: Callable[[], None],
        on_add: Callable[[], None],
        on_update: Callable[[], None],
        on_delete: Callable[[], None],
    ) -> None:
        while True:
            print(f"\n--- {title} ---")
            print("1. Get by ID")
            print("2. Get all")
            print("3. Add")
            print("4. Update")
            print("5. Delete")
            print("0. Back to Main Menu")
            choice = input("Enter choice: ").strip()

            if choice == "1":
                self._execute_safely(on_get_by_id)
            elif choice == "2":
                self._execute_safely(on_get_all)
            elif choice == "3":
                self._execute_safely(on_add)
            elif choice == "4":
                self._execute_safely(on_update)
            elif choice == "5":
                self._execute_safely(on_delete)
            elif choice == "0":
                return
            else:
                print("  [Invalid Choice] Please choose 0-5.")

    # ------------------------------------------------------------------
    # 1. Customer Operations
    # ------------------------------------------------------------------
    def _customer_menu(self) -> None:
        def get_by_id() -> None:
            cid = self._prompt_int("Enter Customer ID", min_value=1)
            customer = self._customers().get_customer_by_id(cid)
            print(customer if customer else f"  Customer ID {cid} not found.")

        def get_all() -> None:
            customers = self._customers().get_all_customers()
            print(f"\n  Found {len(customers)} customer(s):")
            for c in customers:
                print(f"  - {c}")

        def add() -> None:
            first = self._prompt_non_blank("First Name")
            last = self._prompt_non_blank("Last Name")
            phone = self._prompt_non_blank("Phone")
            address = self._prompt_optional("Address")
            created = self._customers().add_customer(
                Customer(first_name=first, last_name=last, phone=phone, address=address)
            )
            print(f"  Added: {created}")

        def update() -> None:
            cid = self._prompt_int("Customer ID to update", min_value=1)
            existing = self._customers().get_customer_by_id(cid)
            if existing is None:
                print(f"  Customer ID {cid} not found.")
                return
            first = self._prompt_optional("First Name", existing.first_name)
            last = self._prompt_optional("Last Name", existing.last_name)
            phone = self._prompt_optional("Phone", existing.phone)
            address = self._prompt_optional("Address", existing.address)
            updated = self._customers().update_customer(
                Customer(
                    customer_id=cid,
                    first_name=first,
                    last_name=last,
                    phone=phone,
                    address=address,
                )
            )
            print(f"  Updated: {updated}")

        def delete() -> None:
            cid = self._prompt_int("Customer ID to delete", min_value=1)
            deleted = self._customers().delete_customer(cid)
            print("  Customer deleted." if deleted else f"  Customer ID {cid} not found.")

        self._run_crud_menu("Customer Operations", get_by_id, get_all, add, update, delete)

    # ------------------------------------------------------------------
    # 2. Restaurant Operations
    # ------------------------------------------------------------------
    def _restaurant_menu(self) -> None:
        def get_by_id() -> None:
            rid = self._prompt_int("Enter Restaurant ID", min_value=1)
            rest = self._restaurants().get_restaurant_by_id(rid)
            print(rest if rest else f"  Restaurant ID {rid} not found.")

        def get_all() -> None:
            restaurants = self._restaurants().get_all_restaurants()
            print(f"\n  Found {len(restaurants)} restaurant(s):")
            for r in restaurants:
                print(f"  - {r}")

        def add() -> None:
            name = self._prompt_non_blank("Restaurant Name")
            cuisine = self._prompt_optional("Cuisine")
            city = self._prompt_optional("City")
            cap = self._prompt_int("Capacity Per Hour", min_value=0)
            created = self._restaurants().add_restaurant(
                Restaurant(name=name, cuisine=cuisine, city=city, capacity_per_hour=cap)
            )
            print(f"  Added: {created}")

        def update() -> None:
            rid = self._prompt_int("Restaurant ID to update", min_value=1)
            existing = self._restaurants().get_restaurant_by_id(rid)
            if existing is None:
                print(f"  Restaurant ID {rid} not found.")
                return
            name = self._prompt_optional("Restaurant Name", existing.name)
            cuisine = self._prompt_optional("Cuisine", existing.cuisine)
            city = self._prompt_optional("City", existing.city)
            cap_raw = self._prompt_optional("Capacity Per Hour", str(existing.capacity_per_hour))
            updated = self._restaurants().update_restaurant(
                Restaurant(
                    restaurant_id=rid,
                    name=name,
                    cuisine=cuisine,
                    city=city,
                    capacity_per_hour=int(cap_raw),
                )
            )
            print(f"  Updated: {updated}")

        def delete() -> None:
            rid = self._prompt_int("Restaurant ID to delete", min_value=1)
            deleted = self._restaurants().delete_restaurant(rid)
            print("  Restaurant deleted." if deleted else f"  Restaurant ID {rid} not found.")

        self._run_crud_menu("Restaurant Operations", get_by_id, get_all, add, update, delete)

    # ------------------------------------------------------------------
    # 3. Menu Item Operations
    # ------------------------------------------------------------------
    def _menu_item_menu(self) -> None:
        def get_by_id() -> None:
            mid = self._prompt_int("Enter MenuItem ID", min_value=1)
            item = self._menu_items().get_menu_item_by_id(mid)
            print(item if item else f"  MenuItem ID {mid} not found.")

        def get_all() -> None:
            items = self._menu_items().get_all_menu_items()
            print(f"\n  Found {len(items)} menu item(s):")
            for m in items:
                print(f"  - {m}")

        def add() -> None:
            rid = self._prompt_int("Restaurant ID", min_value=1)
            name = self._prompt_non_blank("Item Name")
            price = self._prompt_float("Price", min_value=0.0)
            created = self._menu_items().add_menu_item(
                MenuItem(restaurant_id=rid, item_name=name, price=price)
            )
            print(f"  Added: {created}")

        def update() -> None:
            mid = self._prompt_int("MenuItem ID to update", min_value=1)
            existing = self._menu_items().get_menu_item_by_id(mid)
            if existing is None:
                print(f"  MenuItem ID {mid} not found.")
                return
            rid_raw = self._prompt_optional("Restaurant ID", str(existing.restaurant_id))
            name = self._prompt_optional("Item Name", existing.item_name)
            price_raw = self._prompt_optional("Price", str(existing.price))
            updated = self._menu_items().update_menu_item(
                MenuItem(
                    item_id=mid,
                    restaurant_id=int(rid_raw),
                    item_name=name,
                    price=float(price_raw),
                )
            )
            print(f"  Updated: {updated}")

        def delete() -> None:
            mid = self._prompt_int("MenuItem ID to delete", min_value=1)
            deleted = self._menu_items().delete_menu_item(mid)
            print("  MenuItem deleted." if deleted else f"  MenuItem ID {mid} not found.")

        self._run_crud_menu("Menu Item Operations", get_by_id, get_all, add, update, delete)

    # ------------------------------------------------------------------
    # 4. Rider Operations
    # ------------------------------------------------------------------
    def _rider_menu(self) -> None:
        def get_by_id() -> None:
            rid = self._prompt_int("Enter Rider ID", min_value=1)
            rider = self._riders().get_rider_by_id(rid)
            print(rider if rider else f"  Rider ID {rid} not found.")

        def get_all() -> None:
            riders = self._riders().get_all_riders()
            print(f"\n  Found {len(riders)} rider(s):")
            for r in riders:
                print(f"  - {r}")

        def add() -> None:
            first = self._prompt_non_blank("First Name")
            last = self._prompt_non_blank("Last Name")
            vehicle = self._prompt_optional("Vehicle Type (Bike/Scooter/Bicycle)", "Bike")
            status = self._prompt_optional("Status (Available/Busy/Offline)", "Available")
            created = self._riders().add_rider(
                Rider(first_name=first, last_name=last, vehicle_type=vehicle, status=status)
            )
            print(f"  Added: {created}")

        def update() -> None:
            rid = self._prompt_int("Rider ID to update", min_value=1)
            existing = self._riders().get_rider_by_id(rid)
            if existing is None:
                print(f"  Rider ID {rid} not found.")
                return
            first = self._prompt_optional("First Name", existing.first_name)
            last = self._prompt_optional("Last Name", existing.last_name)
            vehicle = self._prompt_optional("Vehicle Type", existing.vehicle_type)
            status = self._prompt_optional("Status (Available/Busy/Offline)", existing.status)
            updated = self._riders().update_rider(
                Rider(
                    rider_id=rid,
                    first_name=first,
                    last_name=last,
                    vehicle_type=vehicle,
                    status=status,
                )
            )
            print(f"  Updated: {updated}")

        def delete() -> None:
            rid = self._prompt_int("Rider ID to delete", min_value=1)
            deleted = self._riders().delete_rider(rid)
            print("  Rider deleted." if deleted else f"  Rider ID {rid} not found.")

        self._run_crud_menu("Rider Operations", get_by_id, get_all, add, update, delete)

    # ------------------------------------------------------------------
    # 5. Order Operations
    # ------------------------------------------------------------------
    def _order_menu(self) -> None:
        def get_by_id() -> None:
            oid = self._prompt_int("Enter Order ID", min_value=1)
            order = self._orders().get_order_by_id(oid)
            print(f"  {order}")
            for item in order.items:
                print(f"     * {item}")

        def get_all() -> None:
            orders = self._orders().get_all_orders()
            print(f"\n  Found {len(orders)} order(s):")
            for o in orders:
                print(f"  - {o} (Items: {len(o.items)})")

        def add() -> None:
            cust_id = self._prompt_int("Customer ID", min_value=1)
            rest_id = self._prompt_int("Restaurant ID", min_value=1)
            rider_id = self._prompt_int("Available Rider ID", min_value=1)
            item_count = self._prompt_int("How many distinct menu items in this order?", min_value=0)
            items = []
            for idx in range(item_count):
                print(f"  -- Item {idx + 1} --")
                item_id = self._prompt_int("    MenuItem ID", min_value=1)
                qty = self._prompt_int("    Quantity", min_value=1)
                items.append(OrderItem(item_id=item_id, quantity=qty))
            new_order = Order(
                customer_id=cust_id,
                restaurant_id=rest_id,
                rider_id=rider_id,
                items=items,
                status="Placed",
            )
            created = self._orders().add_order(new_order)
            print(f"  Order Placed: {created}")

        def update() -> None:
            oid = self._prompt_int("Order ID to update", min_value=1)
            existing = self._orders().get_order_by_id(oid)
            status = self._prompt_optional("Status (Placed/Preparing/Delivered/Cancelled)", existing.status)
            rider_raw = self._prompt_optional("Rider ID", str(existing.rider_id or ""))
            total_raw = self._prompt_optional("Total Amount", str(existing.total_amount))
            existing.status = status
            existing.rider_id = int(rider_raw)
            existing.total_amount = float(total_raw)
            updated = self._orders().update_order(existing)
            print(f"  Updated: {updated}")

        def delete() -> None:
            oid = self._prompt_int("Order ID to delete", min_value=1)
            deleted = self._orders().delete_order(oid)
            print("  Order deleted." if deleted else f"  Order ID {oid} not found.")

        self._run_crud_menu("Order Operations", get_by_id, get_all, add, update, delete)

    # ------------------------------------------------------------------
    # 6. Order Item Operations
    # ------------------------------------------------------------------
    def _order_item_menu(self) -> None:
        def get_by_id() -> None:
            oi_id = self._prompt_int("Enter OrderItem ID", min_value=1)
            oi = self._order_items().get_order_item_by_id(oi_id)
            print(oi if oi else f"  OrderItem ID {oi_id} not found.")

        def get_all() -> None:
            items = self._order_items().get_all_order_items()
            print(f"\n  Found {len(items)} order item(s) (showing up to 25):")
            for oi in items[:25]:
                print(f"  - ID={oi.order_item_id} | Order={oi.order_id} | {oi}")
            if len(items) > 25:
                print(f"  ... and {len(items) - 25} more.")

        def add() -> None:
            oid = self._prompt_int("Order ID", min_value=1)
            mid = self._prompt_int("MenuItem ID", min_value=1)
            qty = self._prompt_int("Quantity", min_value=1)
            created = self._order_items().add_order_item(
                OrderItem(order_id=oid, item_id=mid, quantity=qty)
            )
            print(f"  Added: ID={created.order_item_id}, Order={created.order_id}, Qty={created.quantity}")

        def update() -> None:
            oi_id = self._prompt_int("OrderItem ID to update", min_value=1)
            existing = self._order_items().get_order_item_by_id(oi_id)
            if existing is None:
                print(f"  OrderItem ID {oi_id} not found.")
                return
            oid_raw = self._prompt_optional("Order ID", str(existing.order_id))
            mid_raw = self._prompt_optional("MenuItem ID", str(existing.item_id))
            qty_raw = self._prompt_optional("Quantity", str(existing.quantity))
            updated = self._order_items().update_order_item(
                OrderItem(
                    order_item_id=oi_id,
                    order_id=int(oid_raw),
                    item_id=int(mid_raw),
                    quantity=int(qty_raw),
                )
            )
            print(f"  Updated: ID={updated.order_item_id}, Qty={updated.quantity}")

        def delete() -> None:
            oi_id = self._prompt_int("OrderItem ID to delete", min_value=1)
            deleted = self._order_items().delete_order_item(oi_id)
            print("  OrderItem deleted." if deleted else f"  OrderItem ID {oi_id} not found.")

        self._run_crud_menu("Order Item Operations", get_by_id, get_all, add, update, delete)

    # ------------------------------------------------------------------
    # 7. Domain Operations
    # ------------------------------------------------------------------
    def _domain_operations_menu(self) -> None:
        while True:
            print("\n--- Domain Operations (Section 4.1 & Live DB) ---")
            print("1. Run Standalone Sprint 2 OOP Domain Demo (No DB required)")
            print("2. Place Order with Payment & Capacity Validation (DB)")
            print("3. Check Restaurant Capacity (DB)")
            print("4. Update MenuItem Price (DB)")
            print("5. Assign Rider to Order (DB)")
            print("6. Mark Order Delivered & Free Rider (DB)")
            print("7. Check Delivery Timeouts (Monitor)")
            print("0. Back to Main Menu")
            choice = input("Enter choice: ").strip()

            if choice == "1":
                run_domain_demo()
            elif choice == "2":
                def _place() -> None:
                    cust_id = self._prompt_int("Customer ID", min_value=1)
                    rest_id = self._prompt_int("Restaurant ID", min_value=1)
                    rider_id = self._prompt_int("Available Rider ID", min_value=1)
                    item_id = self._prompt_int("MenuItem ID", min_value=1)
                    qty = self._prompt_int("Quantity", min_value=1)
                    auth = self._prompt_optional("Authorize payment? (yes/no)", "yes").lower() == "yes"
                    card = self._prompt_optional("Card last 4 digits", "4242")

                    menu_item = self._menu_items().get_menu_item_by_id(item_id)
                    if menu_item is None:
                        raise InvalidMenuItemError(f"MenuItem ID {item_id} does not exist.")
                    order = Order(
                        customer_id=cust_id,
                        restaurant_id=rest_id,
                        rider_id=rider_id,
                        items=[OrderItem(menu_item=menu_item, quantity=qty)],
                    )
                    svc = self._orders()
                    if hasattr(svc, "place_order"):
                        saved = svc.place_order(order, payment_authorized=auth, card_last4=card)  # type: ignore[attr-defined]
                    else:
                        saved = svc.add_order(order)
                    print(f"  Order Confirmed! {saved}")

                self._execute_safely(_place)
            elif choice == "3":
                def _capacity() -> None:
                    rid = self._prompt_int("Restaurant ID", min_value=1)
                    rest = self._restaurants().get_restaurant_by_id(rid)
                    if rest is None:
                        print(f"  Restaurant ID {rid} not found.")
                        return
                    print(
                        f"  {rest.name}: Queue={rest.current_queue_size}/{rest.capacity_per_hour} "
                        f"| At Capacity={rest.is_at_capacity()}"
                    )

                self._execute_safely(_capacity)
            elif choice == "4":
                def _price_update() -> None:
                    mid = self._prompt_int("MenuItem ID", min_value=1)
                    new_price = self._prompt_float("New Price", min_value=0.0)
                    svc = self._menu_items()
                    if hasattr(svc, "update_price"):
                        updated = svc.update_price(mid, new_price)  # type: ignore[attr-defined]
                    else:
                        item = svc.get_menu_item_by_id(mid)
                        if item is None:
                            raise ValueError(f"MenuItem ID {mid} does not exist.")
                        item.update_price(new_price)
                        updated = svc.update_menu_item(item)
                    print(f"  Price Updated: {updated}")

                self._execute_safely(_price_update)
            elif choice == "5":
                def _assign() -> None:
                    oid = self._prompt_int("Order ID", min_value=1)
                    rid = self._prompt_int("Rider ID", min_value=1)
                    svc = self._orders()
                    if hasattr(svc, "assign_rider"):
                        updated = svc.assign_rider(oid, rid)  # type: ignore[attr-defined]
                        print(f"  Rider Assigned: {updated}")
                    else:
                        print("  Rider assignment is unsupported by the active OrderService.")

                self._execute_safely(_assign)
            elif choice == "6":
                def _deliver() -> None:
                    oid = self._prompt_int("Order ID to mark Delivered", min_value=1)
                    svc = self._orders()
                    if hasattr(svc, "mark_delivered"):
                        updated = svc.mark_delivered(oid)  # type: ignore[attr-defined]
                        print(f"  Order Delivered: {updated}")

                self._execute_safely(_deliver)
            elif choice == "7":
                def _timeouts() -> None:
                    orders = self._orders().get_all_orders()
                    self._delivery_monitor.check_timeouts(orders)
                    print("  All active orders are within the configured delivery window.")

                self._execute_safely(_timeouts)
            elif choice == "0":
                return
            else:
                print("  [Invalid Choice] Please choose 0-7.")

    # ------------------------------------------------------------------
    # 8. Reports
    # ------------------------------------------------------------------
    def _reports_menu(self) -> None:
        def run_all_reports() -> None:
            orders = self._orders().get_all_orders()
            order_items = self._order_items().get_all_order_items()
            riders = self._riders().get_all_riders()

            print("\n========== FOODEXPRESS ANALYTICS REPORTS ==========")
            print("\n1. Top Selling Items (Top 5):")
            for row in self._report_generator.get_top_selling_items(order_items, top_n=5):
                print(f"   - {row['item_name']} (ID={row['item_id']}): {row['total_quantity']} units")

            print("\n2. Busiest Restaurants (Top 5):")
            for row in self._report_generator.get_busiest_restaurants(orders, top_n=5):
                print(
                    f"   - {row['restaurant_name']} (ID={row['restaurant_id']}): "
                    f"{row['order_count']} order(s)"
                )

            print("\n3. Average Delivery Time by Restaurant (minutes):")
            avg_times = self._report_generator.get_average_delivery_time_by_restaurant(orders)
            for rest_id, avg_min in avg_times.items():
                label = (
                    f"{avg_min:.2f} min"
                    if avg_min is not None
                    else "N/A (Sprint 1 schema stores OrderDate only, no DeliveredAt timestamp)"
                )
                print(f"   - Restaurant #{rest_id}: {label}")

            print("\n4. Idle Riders (AVAILABLE > 30 mins):")
            # Note: Sprint 1 dbo.Rider has no IdleSince column; if missing, demonstrate or report clearly
            idle = self._report_generator.get_idle_riders(riders, idle_threshold_minutes=30.0)
            if idle:
                for row in idle:
                    print(f"   - {row['rider_name']} ({row['vehicle_type']}): {row['idle_minutes']} min")
            else:
                print("   - No idle riders exceeding threshold (or IdleSince timestamp not stored in DB).")

            print("\n5. Revenue by Restaurant:")
            for rest_id, revenue in self._report_generator.get_revenue_by_restaurant(orders).items():
                print(f"   - Restaurant #{rest_id}: Rs. {revenue:.2f}")

            print("\n6. Frequent Customers (> 1 order):")
            freq = self._report_generator.get_frequent_customers(orders, min_orders=1)
            if freq:
                for row in freq:
                    print(f"   - {row['customer_name']} (ID={row['customer_id']}): {row['order_count']} orders")
            else:
                print("   - No customers exceed the threshold yet (each sample customer has 1 order).")

        self._execute_safely(run_all_reports)

    # ------------------------------------------------------------------
    # 9. Concurrency Demonstration
    # ------------------------------------------------------------------
    def _concurrency_menu(self) -> None:
        def run_concurrency_demo() -> None:
            print("\n========== CONCURRENCY DEMONSTRATION (ThreadPoolExecutor) ==========")

            c1 = Customer(1, "Rahul", "Sharma", "9876543210", "Delhi", location=Coordinate(12.9716, 77.5946))
            r1 = Restaurant(1, "Spice Garden", "South Indian", "Chennai", 15, current_queue_size=2, location=Coordinate(12.9716, 77.5946))
            r2 = Restaurant(2, "Biryani House", "North Indian", "Hyderabad", 15, current_queue_size=3, location=Coordinate(12.9800, 77.6000))
            dosa = MenuItem(1, 1, "Masala Dosa", 80.0)
            biryani = MenuItem(5, 2, "Chicken Biryani", 220.0)

            riders = [
                Rider(1, "Amit", "Verma", "9811112222", "Bike", "Available", location=Coordinate(12.9722, 77.5955)),
                Rider(2, "Sanjay", "Pillai", "9822223333", "Bike", "Available", location=Coordinate(12.9900, 77.6100)),
                Rider(3, "Kiran", "Rao", "9833334444", "Scooter", "Available", location=Coordinate(12.9740, 77.5960)),
                Rider(4, "Ravi", "Kumar", "9844445555", "Scooter", "Busy", location=Coordinate(12.9716, 77.5946)),
            ]

            sample_order = Order(501, c1, r1, [OrderItem(menu_item=dosa, quantity=2)])

            # Scenario 1: Parallel rider matching + sequential vs concurrent timing
            print("\n[Scenario 1] Parallel Rider Matching (with before/after timestamps):")
            cmp_res = self._dispatch_service.compare_sequential_vs_parallel_matching(
                sample_order, riders, simulated_io_delay=0.08
            )
            print(f"   Started At   : {cmp_res['started_at'].strftime('%H:%M:%S.%f')[:-3]}")
            print(f"   Completed At : {cmp_res['completed_at'].strftime('%H:%M:%S.%f')[:-3]}")
            print(f"   Sequential   : {cmp_res['sequential_ms']} ms")
            print(f"   Concurrent   : {cmp_res['concurrent_ms']} ms (Speedup: {cmp_res['speedup']}x)")
            print(f"   Best Rider   : {cmp_res['best_rider']}")

            # Scenario 2: Multi-restaurant order fan-out
            print("\n[Scenario 2] Multi-Restaurant Order Fan-Out:")
            sub1 = Order(502, c1, r1, [OrderItem(menu_item=dosa, quantity=1)])
            sub2 = Order(503, c1, r2, [OrderItem(menu_item=biryani, quantity=1)])
            fan_res = self._dispatch_service.fan_out_multi_restaurant_orders(
                [sub1, sub2], simulated_io_delay=0.05
            )
            print(
                f"   Succeeded: {len(fan_res['succeeded'])}, Failed: {len(fan_res['failed'])}, "
                f"Elapsed: {fan_res['elapsed_ms']} ms"
            )

            # Scenario 3: Delivery ETA recalculation
            print("\n[Scenario 3] Delivery ETA Recalculation:")
            eta_res = self._dispatch_service.recalculate_delivery_etas(
                [sample_order, sub1, sub2], simulated_io_delay=0.05
            )
            for oid, eta in eta_res["updated_etas"].items():
                print(f"   Order #{oid} -> Updated ETA: {eta} mins")

            # Scenario 4: Dashboard load
            print("\n[Scenario 4] Live Restaurant Dashboard Load:")
            dash = self._dispatch_service.load_dashboard(
                [sample_order, sub1, sub2], riders, simulated_io_delay=0.05
            )
            print(
                f"   Active Queue={dash['active_queue_count']} | "
                f"Available Riders={dash['available_riders']} | "
                f"Busy Riders={dash['busy_riders']} | "
                f"Revenue=Rs. {dash['revenue']:.2f} | "
                f"Elapsed={dash['elapsed_ms']} ms"
            )

        self._execute_safely(run_concurrency_demo)

    # ------------------------------------------------------------------
    # Main Application Loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        """Run the main console menu loop until the user chooses Exit."""
        try:
            while True:
                print("\n========== FOOD EXPRESS ==========")
                print("1. Customer Operations")
                print("2. Restaurant Operations")
                print("3. Menu Item Operations")
                print("4. Rider Operations")
                print("5. Order Operations")
                print("6. Order Item Operations")
                print("7. Domain Operations")
                print("8. Reports")
                print("9. Concurrency Demonstration")
                print("0. Exit")

                choice = input("Select an option (0-9): ").strip()
                if choice == "1":
                    self._customer_menu()
                elif choice == "2":
                    self._restaurant_menu()
                elif choice == "3":
                    self._menu_item_menu()
                elif choice == "4":
                    self._rider_menu()
                elif choice == "5":
                    self._order_menu()
                elif choice == "6":
                    self._order_item_menu()
                elif choice == "7":
                    self._domain_operations_menu()
                elif choice == "8":
                    self._reports_menu()
                elif choice == "9":
                    self._concurrency_menu()
                elif choice == "0":
                    print("\nExiting FoodExpress. Goodbye!")
                    break
                else:
                    print("  [Invalid Choice] Please select an option between 0 and 9.")
        finally:
            DBConnection.close_connection()


def main() -> None:
    app = MainModule()
    app.run()


if __name__ == "__main__":
    main()
