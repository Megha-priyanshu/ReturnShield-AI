
from database import (
    get_connection,
    get_order,
    get_table,
    initialize_database
)

from memory import retain_memory

# ==========================================
# VERIFIED ROOT CAUSES
# ==========================================

VERIFIED_CAUSES = [
    "Manufacturing Defect",
    "Packaging Failure",
    "Logistics Damage",
    "Warehouse Error",
    "Confirmed Return Abuse",
    "No Defect Found"
]

# ==========================================
# INITIALIZE FEEDBACK DATABASE
# ==========================================

def initialize_feedback():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS verified_feedback (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                investigation_id INTEGER UNIQUE NOT NULL,
                order_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                batch_id TEXT NOT NULL,
                predicted_cause TEXT NOT NULL,
                verified_cause TEXT NOT NULL,
                evidence TEXT NOT NULL,
                corrective_action TEXT NOT NULL,
                prediction_correct INTEGER NOT NULL,
                memory_status TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


# ==========================================
# SUBMIT VERIFIED FEEDBACK
# ==========================================

def submit_feedback(
    investigation_id,
    verified_cause,
    evidence,
    corrective_action
):

    initialize_feedback()

    if verified_cause not in VERIFIED_CAUSES:
        raise ValueError("Invalid verified cause.")

    if not evidence.strip():
        raise ValueError("Inspection evidence is required.")

    if not corrective_action.strip():
        raise ValueError("Corrective action is required.")

    investigations = get_table("investigations")

    selected = investigations[
        investigations["investigation_id"]
        == investigation_id
    ]

    if selected.empty:
        raise ValueError("Investigation not found.")

    record = selected.iloc[0].to_dict()

    if record["status"] != "Pending":
        raise ValueError("Investigation already verified.")

    order = get_order(record["order_id"])

    if not order:
        raise ValueError("Order not found.")

    predicted_cause = record["predicted_cause"]

    prediction_correct = int(
        predicted_cause == verified_cause
    )

    if prediction_correct:

        lesson = (
            f"The initial prediction of {predicted_cause} "
            "was supported by human inspection."
        )

    else:

        lesson = (
            f"The initial prediction was {predicted_cause}. "
            f"Human inspection established {verified_cause}. "
            "The verified outcome supersedes the initial "
            "prediction for this investigation."
        )

    # Save feedback locally before calling Hindsight

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO verified_feedback (
                investigation_id,
                order_id,
                product_name,
                batch_id,
                predicted_cause,
                verified_cause,
                evidence,
                corrective_action,
                prediction_correct,
                memory_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(investigation_id) DO UPDATE SET
                verified_cause = excluded.verified_cause,
                evidence = excluded.evidence,
                corrective_action = excluded.corrective_action,
                prediction_correct = excluded.prediction_correct,
                memory_status = 'Pending'
        """, (
            int(investigation_id),
            record["order_id"],
            record["product_name"],
            record["batch_id"],
            predicted_cause,
            verified_cause,
            evidence.strip(),
            corrective_action.strip(),
            prediction_correct,
            "Pending"
        ))

        conn.commit()

    # ======================================
    # CREATE HINDSIGHT EXPERIENCE
    # ======================================

    content = f"""
    ReturnShield AI verified feedback.

    Synthetic prototype investigation.

    Investigation ID: {investigation_id}
    Order ID: {record['order_id']}

    Product: {record['product_name']}
    Product ID: {order['product_id']}
    Manufacturing batch: {record['batch_id']}
    Supplier: {order['supplier_id']}
    Warehouse: {order['warehouse_id']}
    Delivery partner: {order['delivery_partner']}

    Customer complaint:
    {record['complaint']}

    Initial AI prediction:
    {predicted_cause}

    Human-verified root cause:
    {verified_cause}

    Inspection evidence:
    {evidence}

    Corrective action:
    {corrective_action}

    Lesson learned:
    {lesson}

    Apply this experience to relevant future
    investigations involving matching products,
    batches and supporting evidence.

    Do not automatically generalize this outcome
    to unrelated batches or customers.

    Historical evidence supports investigation
    but does not independently confirm a new case.
    """

    # ======================================
    # RETAIN VERIFIED EXPERIENCE
    # ======================================

    try:

        retain_memory(
            content=content,
            context="Human verified investigation feedback",
            document_id=f"feedback-{investigation_id}"
        )

    except Exception:

        with get_connection() as conn:

            conn.execute("""
                UPDATE verified_feedback
                SET memory_status = 'Failed'
                WHERE investigation_id = ?
            """, (int(investigation_id),))

            conn.commit()

        raise

    # ======================================
    # UPDATE INVESTIGATION STATUS
    # ======================================

    with get_connection() as conn:

        conn.execute("""
            UPDATE verified_feedback
            SET memory_status = 'Stored'
            WHERE investigation_id = ?
        """, (int(investigation_id),))

        conn.execute("""
            UPDATE investigations
            SET status = 'Verified'
            WHERE investigation_id = ?
        """, (int(investigation_id),))

        conn.commit()

    return {
        "investigation_id": investigation_id,
        "predicted_cause": predicted_cause,
        "verified_cause": verified_cause,
        "prediction_correct": bool(prediction_correct),
        "memory_status": "Stored",
        "lesson": lesson
    }


# ==========================================
# RETRIEVE FEEDBACK RECORDS
# ==========================================

def get_feedback_records():

    import pandas as pd

    initialize_feedback()

    with get_connection() as conn:

        return pd.read_sql_query(
            """
            SELECT *
            FROM verified_feedback
            ORDER BY feedback_id DESC
            """,
            conn
        )


# ==========================================
# INITIALIZATION TEST
# ==========================================

if __name__ == "__main__":

    initialize_database()
    initialize_feedback()

    print("=" * 50)
    print("ReturnShield AI - Feedback Engine")
    print("=" * 50)

    print("Feedback database initialized successfully.")

    records = get_feedback_records()

    print("Existing feedback records:", len(records))

    print("Feedback engine ready.")
