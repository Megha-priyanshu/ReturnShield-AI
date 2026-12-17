
import sqlite3
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "returnshield.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


def initialize_database():

    datasets = [
        "products",
        "orders",
        "returns",
        "shipments"
    ]

    with get_connection() as conn:

        for table in datasets:

            existing = conn.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type='table' AND name=?
                """,
                (table,)
            ).fetchone()

            if existing is None:

                df = pd.read_csv(
                    DATA_DIR / f"{table}.csv"
                )

                df.to_sql(
                    table,
                    conn,
                    if_exists="fail",
                    index=False
                )

        conn.execute("""
            CREATE TABLE IF NOT EXISTS investigations (
                investigation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL,
                product_name TEXT,
                batch_id TEXT,
                complaint TEXT,
                predicted_cause TEXT,
                recommendation TEXT,
                memory_used INTEGER DEFAULT 0,
                verified_cause TEXT,
                evidence TEXT,
                status TEXT DEFAULT 'Pending',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS screening_results (
                screening_id INTEGER PRIMARY KEY AUTOINCREMENT,
                shipment_id TEXT,
                batch_id TEXT,
                recommendation TEXT,
                risk_level TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS memory_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation TEXT,
                details TEXT,
                status TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


def get_table(table_name):

    allowed_tables = [
        "products",
        "orders",
        "returns",
        "shipments",
        "investigations",
        "screening_results",
        "memory_logs"
    ]

    if table_name not in allowed_tables:
        raise ValueError("Invalid table name")

    with get_connection() as conn:

        return pd.read_sql_query(
            f"SELECT * FROM {table_name}",
            conn
        )


def get_order(order_id):

    with get_connection() as conn:

        df = pd.read_sql_query(
            "SELECT * FROM orders WHERE order_id = ?",
            conn,
            params=(order_id,)
        )

    if df.empty:
        return None

    return df.iloc[0].to_dict()


def get_dashboard_stats():

    returns = get_table("returns")
    orders = get_table("orders")
    shipments = get_table("shipments")
    investigations = get_table("investigations")

    return {
        "total_orders": len(orders),
        "historical_returns": len(returns),
        "manufacturing_defects": int(
            (
                returns["verified_cause"]
                == "Manufacturing Defect"
            ).sum()
        ),
        "historical_corrections": int(
            (
                returns["initial_cause"]
                != returns["verified_cause"]
            ).sum()
        ),
        "pending_shipments": int(
            (
                shipments["status"] == "Pending"
            ).sum()
        ),
        "ai_investigations": len(investigations),
        "total_return_value": float(
            returns["return_value"].sum()
        )
    }


if __name__ == "__main__":

    initialize_database()

    print("ReturnShield database initialized successfully!")

    for table in [
        "products",
        "orders",
        "returns",
        "shipments",
        "investigations",
        "screening_results",
        "memory_logs"
    ]:

        print(
            f"{table}: {len(get_table(table))} records"
        )
