
import time

from database import (
    initialize_database,
    get_table,
    get_connection
)

from memory import (
    retain_memory,
    recall_memory,
    client,
    BANK_ID
)

# ==========================================
# INITIALIZE DATABASE
# ==========================================

initialize_database()

returns = get_table("returns")

# ==========================================
# TRACK INGESTED RECORDS
# ==========================================

with get_connection() as conn:

    conn.execute("""
        CREATE TABLE IF NOT EXISTS ingested_memories (
            bank_id TEXT NOT NULL,
            return_id TEXT NOT NULL,
            ingested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (bank_id, return_id)
        )
    """)

    conn.commit()


def already_ingested(return_id):

    with get_connection() as conn:

        result = conn.execute(
            """
            SELECT return_id
            FROM ingested_memories
            WHERE bank_id = ? AND return_id = ?
            """,
            (BANK_ID, return_id)
        ).fetchone()

    return result is not None


def mark_ingested(return_id):

    with get_connection() as conn:

        conn.execute(
            """
            INSERT OR IGNORE INTO ingested_memories
            (bank_id, return_id)
            VALUES (?, ?)
            """,
            (BANK_ID, return_id)
        )

        conn.commit()


# ==========================================
# GENERATE LEARNING LESSON
# ==========================================

def generate_lesson(record):

    initial = record["initial_cause"]
    verified = record["verified_cause"]

    if initial != verified:

        return (
            f"The initial assumption was {initial}, "
            f"but the verified root cause was {verified}. "
            "The initial assumption must not be treated "
            "as a confirmed fact. Future investigations "
            "should prioritize verified evidence."
        )

    return (
        f"The initial assumption of {initial} "
        "was supported by investigation evidence. "
        "Similar future cases should still be "
        "evaluated independently."
    )


# ==========================================
# PREVENTIVE ACTIONS
# ==========================================

def preventive_action(cause):

    actions = {
        "Manufacturing Defect":
            "Inspect affected batches and notify the supplier.",

        "Packaging Failure":
            "Review packaging materials and packing procedures.",

        "Logistics Damage":
            "Inspect transit handling and delivery records.",

        "Warehouse Error":
            "Verify picking, labeling and dispatch procedures.",

        "Confirmed Return Abuse":
            "Request evidence-based human review. "
            "Do not automatically accuse other customers.",

        "No Defect Found":
            "Review the reported issue and provide "
            "appropriate troubleshooting support."
    }

    return actions.get(
        cause,
        "Request further investigation."
    )


# ==========================================
# BUILD EXPERIENCE DOCUMENT
# ==========================================

def build_memory(record):

    lesson = generate_lesson(record)

    action = preventive_action(
        record["verified_cause"]
    )

    return f"""
    ReturnShield AI historical investigation.
    This is a synthetic prototype record.

    Return ID: {record['return_id']}
    Order ID: {record['order_id']}
    Investigation date: {record['return_date']}

    Product: {record['product_name']}
    Product ID: {record['product_id']}
    Manufacturing batch: {record['batch_id']}
    Supplier: {record['supplier_id']}
    Warehouse: {record['warehouse_id']}
    Delivery partner: {record['delivery_partner']}

    Customer complaint:
    {record['complaint']}

    Initial assumption:
    {record['initial_cause']}

    Verified root cause:
    {record['verified_cause']}

    Investigation evidence:
    {record['investigation_evidence']}

    Lesson learned:
    {lesson}

    Recommended preventive action:
    {action}

    Scope:
    This finding applies to the investigated
    incident and supported related evidence.
    Do not automatically generalize it to
    unrelated customers, products or batches.
    """


# ==========================================
# INGEST HISTORICAL EXPERIENCES
# ==========================================

def ingest_all():

    successful = 0
    skipped = 0
    failed = 0

    total = len(returns)

    print("=" * 55)
    print("ReturnShield AI - Historical Memory Ingestion")
    print("=" * 55)

    print(f"Total historical investigations: {total}")
    print()

    for index, record in enumerate(
        returns.to_dict("records"),
        start=1
    ):

        return_id = record["return_id"]

        if already_ingested(return_id):

            skipped += 1

            print(
                f"[{index}/{total}] "
                f"{return_id} - Already ingested"
            )

            continue

        try:

            content = build_memory(record)

            retain_memory(
                content=content,
                context="Verified historical investigation",
                document_id=f"historical-{return_id}"
            )

            mark_ingested(return_id)

            successful += 1

            print(
                f"[{index}/{total}] "
                f"{return_id} - Stored successfully"
            )

            time.sleep(1)

        except Exception as e:

            failed += 1

            print(
                f"[{index}/{total}] "
                f"{return_id} - Failed: "
                f"{type(e).__name__}"
            )

            print("Stopping to avoid repeated API errors.")
            break

    print("\n" + "=" * 55)
    print("INGESTION SUMMARY")
    print("=" * 55)

    print("New records stored:", successful)
    print("Previously ingested:", skipped)
    print("Failed:", failed)

    print(
        "Remaining:",
        total - successful - skipped
    )

    print("\nTesting historical memory retrieval...")

    memories = recall_memory(
        "Verified manufacturing defects and "
        "battery failures in wireless headphones "
        "from manufacturing batch B101."
    )

    print(f"Retrieved {len(memories)} relevant memories.")

    for i, memory in enumerate(memories[:5], start=1):

        print(f"\nMemory {i}:")
        print(memory)


if __name__ == "__main__":

    try:
        ingest_all()

    finally:
        client.close()
