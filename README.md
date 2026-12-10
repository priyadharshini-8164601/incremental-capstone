# FoodExpress – Food Delivery Platform

**Hexaware Training Capstone Project | Python 3.13 | Microsoft SQL Server**

---

# 1. Project Introduction

## What is FoodExpress?

FoodExpress is a **menu-driven, console-based Food Delivery Management System** developed using Python and Microsoft SQL Server.

The project represents a food delivery platform for a fictional company called **Urban Bite Technologies**. It connects customers, restaurants, and delivery riders through a centralized application.

The main purpose of this project is to automate important food delivery operations that would otherwise require manual coordination.

### The problem we are solving

In a traditional food delivery process, restaurant orders, rider availability, delivery assignments, and order tracking may require manual coordination.

FoodExpress aims to simplify these operations by providing:

- Centralized customer, restaurant, menu, rider, and order management.
- Automated rider assignment based on availability, proximity, and current workload.
- Restaurant order queue and capacity management.
- Order processing and payment validation.
- Delivery monitoring and operational reports.
- Concurrent processing for independent operations.

### Main Participants

| Participant | Responsibility |
|---|---|
| Customer | Places orders and views order information. |
| Restaurant | Manages menu items, prices, and order capacity. |
| Rider | Accepts deliveries and updates delivery status. |

---

# 2. Project Goals

The main objectives of FoodExpress are:

1. Design and implement a relational database using SQL Server.
2. Develop application entities using object-oriented programming.
3. Implement CRUD operations for all six database entities.
4. Apply encapsulation, inheritance, abstraction, and polymorphism.
5. Connect Python with SQL Server using `pyodbc`.
6. Implement business rules and custom exception handling.
7. Generate operational and revenue reports.
8. Demonstrate concurrent processing using Python threads.
9. Verify application functionality using pytest and mocking.
10. Develop a complete menu-driven console application.

---

# 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13 | Main programming language |
| Microsoft SQL Server | Relational database |
| SQL Server Management Studio (SSMS) | Database creation and management |
| pyodbc | Python-to-SQL Server connectivity |
| ODBC Driver 17/18 | SQL Server communication |
| concurrent.futures | Concurrent task execution |
| threading.Lock | Synchronization of shared resources |
| pytest | Unit testing |
| unittest.mock | Mocking database and service dependencies |
| Git and GitHub | Version control and source code management |
| Visual Studio Code | Development environment |

---

# 4. Application Architecture

FoodExpress follows a **layered architecture**. Each layer has a separate responsibility.

This separation makes the application easier to understand, maintain, test, and extend.

```text
                 USER
                  |
                  v
          +---------------+
          |     MAIN      |
          | Console Menu  |
          +---------------+
                  |
                  v
          +---------------+
          |      DAO      |
          | Service Layer |
          +---------------+
                  |
                  v
          +---------------+
          |  UTIL / DB    |
          | DB Connection |
          +---------------+
                  |
                  v
          +---------------+
          | SQL SERVER    |
          | FoodExpressDB |
          +---------------+

     Supporting Layers:
     ENTITY     - Application objects and business rules
     EXCEPTION  - Custom exception classes
     TESTS      - Unit and integration testing
```

## Responsibilities of Each Layer

| Layer | What it does | Why it is needed |
|---|---|---|
| `entity` | Defines application objects and their behaviour. | Represents real-world entities. |
| `dao` | Defines service contracts and implements CRUD/database operations. | Separates business operations and database access from the console. |
| `exception` | Defines custom exceptions. | Handles application-specific errors clearly. |
| `util` | Manages configuration and database connections. | Avoids repeating connection logic. |
| `main` | Provides the console menu and handles user interaction. | Acts as the entry point of the application. |
| `tests` | Contains automated tests. | Verifies correctness without depending on manual testing. |

---

# 5. Project Folder Structure and File Explanation

The project is organized into separate packages according to their responsibilities.

```text
FoodExpress/
│
├── entity/
├── dao/
├── exception/
├── util/
├── main/
├── tests/
│
├── Database/
│   ├── ERDiagram/
│   ├── Scripts/
│   └── README.md
│
├── config.ini
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

## 5.1 Entity Layer – `entity/`

This folder contains the Python classes representing the real-world objects in the food delivery system.

| File | What it contains | Why I created it |
|---|---|---|
| `value_objects.py` | Immutable `Coordinate` value object. | Represents location coordinates used during rider matching. |
| `person.py` | `OrderParticipant` interface and `Person` abstract base class. | Provides common behaviour and a common structure for people in the system. |
| `customer.py` | `Customer` class inheriting from `Person`. | Represents customers and their information. |
| `rider.py` | `Rider` class inheriting from `Person`. | Represents riders and manages rider availability and delivery behaviour. |
| `restaurant.py` | `Restaurant` class with order queue and capacity management. | Ensures restaurants do not accept orders beyond their configured capacity. |
| `menu_item.py` | `MenuItem` class with price validation. | Represents restaurant menu items and ensures valid prices. |
| `order.py` | `Order` class containing customer, restaurant, rider, and order items. | Manages order-level operations and total calculation. |
| `order_item.py` | `OrderItem` class containing a menu item and quantity. | Represents individual items included in an order. |

### Concepts demonstrated in this layer

- Encapsulation
- Inheritance
- Abstraction
- Polymorphism
- Composition
- Constructors and object methods
- Data validation

**Example:** `Customer` and `Rider` inherit common attributes and methods from `Person`, avoiding duplicate code.

## 5.2 DAO Layer – `dao/`

DAO stands for Data Access Object.

This folder contains service contracts, service implementations, and supporting application services.

### Six Main Service Files

| File | Responsibility |
|---|---|
| `customer_service.py` | Customer CRUD operations. |
| `restaurant_service.py` | Restaurant CRUD operations and capacity-related operations. |
| `menu_item_service.py` | Menu item CRUD operations. |
| `rider_service.py` | Rider CRUD operations and rider-related operations. |
| `order_service.py` | Order CRUD operations and order processing. |
| `order_item_service.py` | Order item CRUD operations. |

Each of these six service modules contains:

- An abstract service contract defining the required methods.
- An in-memory implementation for testing business logic without a database.
- A SQL Server implementation for persistent database operations.

Each service follows five CRUD operations:

1. `get_by_id()` – Retrieves a record using its ID.
2. `get_all()` – Retrieves all records.
3. `add()` – Inserts a new record.
4. `update()` – Updates an existing record.
5. `delete()` – Deletes a record.

**Total: 6 services × 5 methods = 30 CRUD methods.**

### Supporting Service Files

| File | Responsibility | Why it is needed |
|---|---|---|
| `database_context.py` | Manages database cursor operations and transactions. | Centralizes database interaction and resource management. |
| `payment_service.py` | Performs payment authorization during checkout. | Separates payment validation from order management. |
| `delivery_monitor_service.py` | Monitors delivery time limits. | Identifies deliveries that exceed the configured delivery window. |
| `dispatch_service.py` | Handles rider matching and concurrency scenarios. | Coordinates rider assignment and parallel operations. |
| `report_generator.py` | Generates six analytical reports. | Provides useful business information from application data. |

### Why separate service files?

Instead of writing all database queries and business operations in one large file, each entity has its own service.

For example, customer-related operations are handled by `customer_service.py`, while order-related operations are handled by `order_service.py`.

This makes the application easier to maintain and test.

## 5.3 Exception Layer – `exception/`

### File: `custom_exceptions.py`

This file contains seven user-defined exception classes.

| Exception | When it is raised |
|---|---|
| `EmptyOrderError` | When an order does not contain any items. |
| `RestaurantAtCapacityError` | When a restaurant has reached its order capacity. |
| `RiderUnavailableError` | When a rider is not available to accept an order. |
| `InvalidMenuItemError` | When an invalid menu item or restaurant-item combination is used. |
| `OrderNotFoundError` | When the requested order does not exist. |
| `PaymentDeclinedError` | When payment authorization fails. |
| `DeliveryTimeoutError` | When delivery exceeds the configured time limit. |

### Why did I create this file?

Built-in Python exceptions do not always clearly describe business rule violations.

Custom exceptions make errors meaningful and allow the main module to handle different application failures separately.

The corresponding service or entity raises the exception, and the main module handles it and displays a suitable message.

## 5.4 Utility Layer – `util/`

This folder contains configuration and database connection utilities.

| File | Responsibility | Why it is needed |
|---|---|---|
| `property_util.py` | Reads database settings from `config.ini` and environment variable overrides. | Keeps configuration separate from application code. |
| `db_connection.py` | Establishes and manages the SQL Server connection using `pyodbc`. | Provides reusable database connectivity. |

### Database Connection Flow

```text
config.ini / Environment Variables
               |
               v
         PropertyUtil
               |
               v
          DBConnection
               |
               v
        DatabaseContext
               |
               v
          DAO Services
               |
               v
          FoodExpressDB
```

This approach avoids hardcoding database credentials in service files.

## 5.5 Main Layer – `main/`

This folder contains the application's entry points.

| File | Responsibility | Why it is needed |
|---|---|---|
| `main_module.py` | Runs the main menu-driven console application. | Provides a single entry point for all application operations. |
| `domain_demo.py` | Demonstrates entity objects and OOP business rules without a database. | Allows the Sprint 2 domain model to be demonstrated independently. |

### Main Console Menu

The main module provides the following options:

```text
========== FOOD EXPRESS ==========

1. Customer Operations
2. Restaurant Operations
3. Menu Item Operations
4. Rider Operations
5. Order Operations
6. Order Item Operations
7. Domain Operations
8. Reports
9. Concurrency Demonstration
0. Exit
```

Each management option provides the corresponding CRUD operations.

The main module also handles user input, validation, exception messages, and navigation between menus.

## 5.6 Testing Layer – `tests/`

This folder contains automated tests.

| File | What it tests |
|---|---|
| `test_entities.py` | Entity classes, OOP concepts, and business rule validations. |
| `test_exceptions.py` | Custom exceptions and boundary conditions. |
| `test_reports.py` | Report generation and analytics calculations. |
| `test_concurrency.py` | Concurrent processing scenarios. |
| `test_services.py` | Service logic, in-memory implementations, and mocked database operations. |
| `test_database.py` | Configuration reading, database connections, and database context. |
| `test_integration_db.py` | Integration with the actual FoodExpressDB database. |

### Testing Approach

- `pytest` is used to execute automated tests.
- `unittest.mock` is used to simulate dependencies such as database access.
- Unit tests can run without a live SQL Server connection.
- Integration tests verify database-connected functionality.

## 5.7 Database Folder – `Database/`

This folder preserves the Sprint 1 database deliverables.

| Folder/File | Purpose |
|---|---|
| `ERDiagram/` | Contains the database entity relationship diagram. |
| `Scripts/` | Contains SQL scripts for database creation, tables, sample data, constraint testing, and verification. |
| `README.md` | Explains the database setup and execution steps. |

The database was developed separately before integrating it with the Python application.

---

# 6. Database Design – Sprint 1

**Database Name: `FoodExpressDB`**

The database contains six main tables.

| Table | Purpose |
|---|---|
| `Customer` | Stores customer information. |
| `Restaurant` | Stores restaurant details and order capacity. |
| `MenuItem` | Stores restaurant menu items and prices. |
| `Rider` | Stores rider information and availability status. |
| `[Order]` | Stores customer orders and their details. |
| `OrderItem` | Stores items and quantities belonging to each order. |

### Database Relationships

- Restaurant → MenuItem: One-to-Many
- Customer → Order: One-to-Many
- Restaurant → Order: One-to-Many
- Rider → Order: One-to-Many
- Order → OrderItem: One-to-Many
- MenuItem → OrderItem: One-to-Many

### Database Constraints

The database uses:

- Primary Keys for unique record identification.
- Foreign Keys for maintaining relationships.
- CHECK constraints for validating values.
- DEFAULT constraints for initial column values.
- Identity columns for automatic ID generation.

### Sample Data

The Sprint 1 database scripts include sample data for all six tables, including 200 OrderItem records.

The data is inserted while respecting the foreign key relationships.

---

# 7. Major Application Workflows

## 7.1 Customer Places an Order

```text
Customer selects a restaurant
           |
           v
Customer selects menu items
           |
           v
Validate menu items and quantities
           |
           v
Calculate order total
           |
           v
Check restaurant capacity
           |
           v
Validate payment
           |
           v
Assign an available rider
           |
           v
Save Order and OrderItems
           |
           v
Order processing continues
```

## 7.2 Automated Rider Assignment

The DispatchService evaluates available riders.

1. Retrieve riders with `AVAILABLE` status.
2. Evaluate rider proximity using coordinates.
3. Consider the current rider workload.
4. Execute rider evaluation concurrently using `ThreadPoolExecutor`.
5. Select a suitable rider.
6. Handle unavailable or busy riders and retry when appropriate.

## 7.3 Restaurant Capacity Management

The Restaurant class and related services manage restaurant order capacity.

Before accepting an order:

1. Check the restaurant's configured capacity.
2. Calculate the current active order queue.
3. Compare the queue with the capacity limit.
4. Accept the order if capacity is available.
5. Raise `RestaurantAtCapacityError` otherwise.

## 7.4 Payment and Delivery Monitoring

- PaymentService validates payment authorization before order confirmation.
- DeliveryMonitorService checks whether an order exceeds the configured delivery time limit.
- Appropriate custom exceptions are raised when business rules are violated.

---

# 8. Report Generation

The `report_generator.py` file contains six analytical methods.

| Report | Purpose |
|---|---|
| Top Selling Items | Identifies menu items with the highest quantities sold. |
| Busiest Restaurants | Identifies restaurants receiving the most orders. |
| Average Delivery Time | Calculates average delivery duration by restaurant. |
| Idle Riders | Identifies riders who have remained idle beyond the configured threshold. |
| Revenue by Restaurant | Calculates revenue generated by each restaurant. |
| Frequent Customers | Identifies customers who place orders frequently. |

These reports help demonstrate collection processing, aggregation, filtering, and sorting in Python.

---

# 9. Concurrency Implementation

Concurrency is implemented using Python's `concurrent.futures.ThreadPoolExecutor`.

The purpose is to execute independent tasks concurrently instead of waiting for each task to finish sequentially.

Four scenarios are included:

| Scenario | Description |
|---|---|
| Parallel Rider Matching | Evaluates available riders concurrently. |
| Multi-Restaurant Order Fan-out | Processes independent restaurant suborders concurrently. |
| Delivery ETA Recalculation | Recalculates delivery estimates for multiple active orders concurrently. |
| Dashboard Data Loading | Loads queue information, active riders, and today's revenue concurrently. |

`threading.Lock` is used where shared state requires synchronization.

Execution timestamps are used to demonstrate the time taken by concurrent operations.

---

# 10. Database Compatibility and Known Limitations

The original Sprint 1 database schema was preserved during application development.

Some advanced application features require information that is not included in the original six-table schema.

| Missing database information | Application approach |
|---|---|
| Rider coordinates | Uses the `Coordinate` value object in domain and rider-matching workflows. |
| Rider idle timestamp | Uses in-memory `idle_since` information when available. |
| Order delivery timestamp | Uses in-memory `delivered_at` information for delivery-time calculations. |
| Restaurant current queue size | Calculates active orders dynamically. |
| Payment records | Payment validation is handled through `PaymentService`. |

Therefore, some advanced reports and workflows use in-memory information rather than historical information stored in SQL Server.

Historical delivery analytics and persistent rider location tracking would require additional database fields or tables in a future schema enhancement.

---

# 11. Sprint-wise Project Development

The project follows the four-sprint development plan provided in the Hexaware case study.

## Sprint 1 – Database Design and Development

**Goal:** Build the database foundation.

Work completed:

- Created the `FoodExpressDB` database.
- Designed the ER diagram.
- Created six relational tables.
- Defined primary keys and foreign keys.
- Implemented required CHECK and DEFAULT constraints.
- Inserted sample data.
- Performed database constraint and verification testing.

**Main deliverables:** ER diagram, SQL scripts, sample data, and database verification.

## Sprint 2 – Object-Oriented Programming

**Goal:** Develop the application's entity classes and business rules.

Work included:

- Created the `Person` abstract base class.
- Implemented `Customer` and `Rider` inheritance.
- Created Restaurant, MenuItem, Order, and OrderItem classes.
- Implemented encapsulation and validation.
- Demonstrated polymorphism and composition.
- Created a standalone domain demonstration.

**Main deliverables:** Entity classes, class hierarchy, business rules, and domain demo.

## Sprint 3 – Advanced Programming

**Goal:** Implement service contracts, exception handling, reports, and concurrency.

Work included:

- Defined six abstract service contracts.
- Implemented 30 CRUD method contracts.
- Created seven custom exceptions.
- Developed in-memory service implementations.
- Implemented six ReportGenerator methods.
- Developed four concurrency scenarios.
- Added payment and delivery monitoring services.

**Main deliverables:** Service layer, custom exceptions, reports, and concurrency demonstrations.

## Sprint 4 – Database Connectivity, Testing, and Integration

**Goal:** Connect the application with SQL Server and complete the console application.

Work included:

- Implemented PropertyUtil and DBConnection.
- Created DatabaseContext.
- Implemented SQL Server CRUD operations using parameterized queries.
- Developed the main menu-driven console application.
- Added input validation and exception handling.
- Created automated unit tests using pytest and unittest.mock.
- Added database integration testing.
- Prepared project documentation.

**Main deliverables:** Database-connected application, console menu, tests, README, and final demonstration.

---

# 12. Installation and Configuration

## Prerequisites

Install the following:

- Python 3.13
- Microsoft SQL Server / SQL Server Express
- SQL Server Management Studio
- ODBC Driver 17 or 18 for SQL Server
- Python dependencies from `requirements.txt`

## Database Configuration

The project uses `config.ini` for database settings.

Example:

```ini
[DATABASE]
driver = ODBC Driver 17 for SQL Server
server = .\SQLEXPRESS
port = 1433
database = FoodExpressDB
trusted_connection = yes
trust_server_certificate = yes
username =
password =
```

Windows Authentication is used for the local SQL Server connection.

Environment variables can override the configuration values when required.

**Important:** Do not commit actual database passwords or sensitive credentials to GitHub.

## Database Setup

Execute the SQL scripts in the following order:

1. `01_CreateDatabase.sql`
2. `02_CreateTables.sql`
3. `03_InsertSampleData.sql`
4. `04_ConstraintTesting.sql`
5. `05_VerificationQueries.sql`

Refer to `Database/README.md` for detailed database setup instructions.

## Install Python Dependencies

From the project root:

```bash
pip install -r requirements.txt
```

---

# 13. Running the Application

## Full Console Application

```bash
python -m main.main_module
```

## Standalone OOP Demonstration

```bash
python -m main.domain_demo
```

The standalone domain demonstration does not require a database connection.

---

# 14. Running the Tests

## Unit Tests

Unit tests use in-memory implementations and mocked dependencies.

```bash
pytest -m "not integration" -v
```

## Database Integration Test

In PowerShell:

```powershell
$env:RUN_DB_INTEGRATION="1"
pytest tests/test_integration_db.py -v
```

The integration test uses the configured FoodExpressDB connection and should clean up its own test records.

---

# 15. Expected Application Output

The main application starts with a menu-driven console interface.

```text
========== FOOD EXPRESS ==========

1. Customer Operations
2. Restaurant Operations
3. Menu Item Operations
4. Rider Operations
5. Order Operations
6. Order Item Operations
7. Domain Operations
8. Reports
9. Concurrency Demonstration
0. Exit

Select an option:
```

Users can select an operation, perform the required actions, view results, and return to the main menu.

---

# 16. Key Learning Outcomes

Through this project, I applied the following concepts:

- Relational database design and SQL constraints.
- Python object-oriented programming.
- Abstract classes and inheritance.
- Encapsulation, polymorphism, and composition.
- Layered software architecture.
- CRUD operations and database connectivity.
- Parameterized SQL queries.
- Exception handling and custom exceptions.
- Python collections and data processing.
- Concurrent programming using ThreadPoolExecutor.
- Unit testing and mocking.
- Integration testing.
- Git and GitHub project management.

---

# 17. Conclusion

FoodExpress brings together database development, Python programming, object-oriented design, application architecture, and testing in one practical project.

The application demonstrates how a food delivery platform can manage customers, restaurants, menu items, riders, and orders through a centralized console-based system.

By following the four-sprint development approach, I gained practical experience in designing a database, building reusable application modules, integrating Python with SQL Server, handling business rules, and testing application functionality.

The project represents the application of the concepts learned during the Hexaware training program to a real-world business scenario.

---

**Project Name:** FoodExpress – Food Delivery Platform  
**Organization:** Hexaware Technologies  
**Project Type:** Training Capstone Project  
**Programming Language:** Python 3.13  
**Database:** Microsoft SQL Server  
**Application Type:** Menu-Driven Console Application