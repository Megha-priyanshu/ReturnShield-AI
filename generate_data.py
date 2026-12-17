
import pandas as pd
import random
from pathlib import Path
from datetime import datetime, timedelta

random.seed(42)

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# ==========================================
# 1. PRODUCT DATASET
# ==========================================

products = [
    ["P001", "Wireless Headphones", "Electronics", "S001", 3000],
    ["P002", "Smartwatch", "Electronics", "S002", 4500],
    ["P003", "Bluetooth Speaker", "Electronics", "S001", 2200],
    ["P004", "Cotton T-Shirt", "Clothing", "S003", 800],
    ["P005", "Running Shoes", "Footwear", "S004", 2500],
    ["P006", "Power Bank", "Electronics", "S002", 1500],
    ["P007", "Laptop Backpack", "Accessories", "S005", 1800],
    ["P008", "Denim Jeans", "Clothing", "S003", 1600],
    ["P009", "Wireless Mouse", "Electronics", "S001", 900],
    ["P010", "Water Bottle", "Lifestyle", "S005", 600]
]

products_df = pd.DataFrame(
    products,
    columns=[
        "product_id",
        "product_name",
        "category",
        "supplier_id",
        "unit_price"
    ]
)

products_df.to_csv(
    DATA_DIR / "products.csv",
    index=False
)

# ==========================================
# 2. ORDER DATASET
# ==========================================

batches = {
    "P001": ["B101", "B102"],
    "P002": ["B201", "B202"],
    "P003": ["B301", "B302"],
    "P004": ["B401", "B402"],
    "P005": ["B501", "B502"],
    "P006": ["B601", "B602"],
    "P007": ["B701", "B702"],
    "P008": ["B801", "B802"],
    "P009": ["B901", "B902"],
    "P010": ["B1001", "B1002"]
}

orders = []

start_date = datetime(2026, 10, 1)

for i in range(1, 201):

    product = random.choice(products)
    product_id = product[0]

    # Ensure enough defective-batch examples
    if i <= 10:
        product = products[0]
        product_id = "P001"
        batch_id = "B101"
    elif i <= 15:
        product = products[0]
        product_id = "P001"
        batch_id = "B102"
    else:
        batch_id = random.choice(
            batches[product_id]
        )

    orders.append({
        "order_id": f"O{i:04d}",
        "customer_id": f"C{random.randint(1, 100):03d}",
        "product_id": product_id,
        "product_name": product[1],
        "supplier_id": product[3],
        "batch_id": batch_id,
        "warehouse_id": random.choice(
            ["W001", "W002", "W003"]
        ),
        "delivery_partner": random.choice(
            ["DP001", "DP002", "DP003"]
        ),
        "order_date": (
            start_date +
            timedelta(days=random.randint(0, 45))
        ).strftime("%Y-%m-%d"),
        "unit_price": product[4]
    })

orders_df = pd.DataFrame(orders)

orders_df.to_csv(
    DATA_DIR / "orders.csv",
    index=False
)

# ==========================================
# 3. RETURN INVESTIGATION DATASET
# ==========================================

scenarios = [
    (
        "Product arrived damaged",
        "Logistics Damage",
        "Packaging Failure",
        "Warehouse inspection found inadequate protective packaging."
    ),
    (
        "Wrong item received",
        "Warehouse Error",
        "Warehouse Error",
        "Packing records confirmed an incorrect item was dispatched."
    ),
    (
        "Product damaged during delivery",
        "Packaging Failure",
        "Logistics Damage",
        "Dispatch and delivery records confirmed transit damage."
    ),
    (
        "Item returned with missing components",
        "Warehouse Error",
        "Confirmed Return Abuse",
        "Documented dispatch and inspection evidence confirmed item substitution."
    ),
    (
        "Product not working as expected",
        "Manufacturing Defect",
        "No Defect Found",
        "Functional inspection passed; the reported issue could not be reproduced."
    )
]

selected_orders = (
    orders[:10] +
    random.sample(orders[15:], 40)
)

returns = []

for i, order in enumerate(
    selected_orders, start=1
):

    if order["batch_id"] == "B101":

        complaint = random.choice([
            "Battery drains very quickly",
            "Headphones are not charging",
            "Device switches off unexpectedly"
        ])

        initial_cause = random.choice([
            "Customer Misuse Suspected",
            "Manufacturing Defect",
            "Unknown"
        ])

        verified_cause = "Manufacturing Defect"

        evidence = (
            "Quality inspection confirmed a battery "
            "manufacturing defect in batch B101."
        )

    else:

        (
            complaint,
            initial_cause,
            verified_cause,
            evidence
        ) = random.choice(scenarios)

    returns.append({
        "return_id": f"R{i:03d}",
        "order_id": order["order_id"],
        "customer_id": order["customer_id"],
        "product_id": order["product_id"],
        "product_name": order["product_name"],
        "supplier_id": order["supplier_id"],
        "batch_id": order["batch_id"],
        "warehouse_id": order["warehouse_id"],
        "delivery_partner": order["delivery_partner"],
        "complaint": complaint,
        "initial_cause": initial_cause,
        "verified_cause": verified_cause,
        "investigation_evidence": evidence,
        "return_date": (
            datetime.strptime(
                order["order_date"], "%Y-%m-%d"
            ) + timedelta(days=random.randint(3, 10))
        ).strftime("%Y-%m-%d"),
        "status": "Verified",
        "return_value": order["unit_price"]
    })

returns_df = pd.DataFrame(returns)

returns_df.to_csv(
    DATA_DIR / "returns.csv",
    index=False
)

# ==========================================
# 4. UPCOMING SHIPMENT DATASET
# ==========================================

shipments = []

for i in range(1, 21):

    if i <= 5:
        product = products[0]
        batch_id = "B101"

    elif i <= 10:
        product = products[0]
        batch_id = "B102"

    else:
        product = random.choice(products[1:])
        batch_id = random.choice(
            batches[product[0]]
        )

    quantity = random.randint(5, 30)

    shipments.append({
        "shipment_id": f"SH{i:03d}",
        "product_id": product[0],
        "product_name": product[1],
        "supplier_id": product[3],
        "batch_id": batch_id,
        "quantity": quantity,
        "unit_price": product[4],
        "shipment_value": quantity * product[4],
        "warehouse_id": random.choice(
            ["W001", "W002", "W003"]
        ),
        "status": "Pending"
    })

shipments_df = pd.DataFrame(shipments)

shipments_df.to_csv(
    DATA_DIR / "shipments.csv",
    index=False
)

# ==========================================
# 5. DATASET SUMMARY
# ==========================================

print("\nReturnShield AI - Dataset Generated")
print("=" * 45)

print("Products:", len(products_df))
print("Orders:", len(orders_df))
print("Returns:", len(returns_df))
print("Shipments:", len(shipments_df))

print("\nVerified Root Causes:")
print(returns_df["verified_cause"].value_counts())

print("\nDataset saved to:", DATA_DIR)
print("\nDataset generation completed successfully!")
