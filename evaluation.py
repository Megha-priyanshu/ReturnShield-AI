
import json
import time
import pandas as pd

from database import get_connection
from agent import analyze_return


# ==========================================
# INITIALIZE EVALUATION DATABASE
# ==========================================

def initialize_evaluation():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS memory_evaluations (
                evaluation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                batch_id TEXT NOT NULL,
                complaint TEXT NOT NULL,
                expected_cause TEXT,
                baseline_cause TEXT NOT NULL,
                memory_cause TEXT NOT NULL,
                baseline_correct INTEGER,
                memory_correct INTEGER,
                baseline_time REAL NOT NULL,
                memory_time REAL NOT NULL,
                memories_retrieved INTEGER NOT NULL,
                baseline_result TEXT NOT NULL,
                memory_result TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


# ==========================================
# NORMALIZE ROOT CAUSE
# ==========================================

def normalize_cause(value):

    return " ".join(
        str(value or "").strip().lower().split()
    )


# ==========================================
# RUN SINGLE EXPERIMENT
# ==========================================

def run_experiment(order, complaint, use_memory):

    start = time.perf_counter()

    result = analyze_return(
        order,
        complaint,
        use_memory
    )

    elapsed = round(
        time.perf_counter() - start,
        2
    )

    return {
        "result": result,
        "response_time": elapsed,
        "predicted_cause": result.get(
            "predicted_cause",
            "Insufficient Evidence"
        ),
        "memory_count": result.get(
            "memory_count",
            0
        )
    }


# ==========================================
# MEMORY ON VS MEMORY OFF
# ==========================================

def compare_memory(
    order,
    complaint,
    expected_cause=None
):

    if not complaint.strip():

        raise ValueError(
            "Customer complaint is required."
        )

    # Baseline investigation

    baseline = run_experiment(
        order,
        complaint,
        use_memory=False
    )

    # Hindsight-powered investigation

    memory = run_experiment(
        order,
        complaint,
        use_memory=True
    )

    baseline_correct = None
    memory_correct = None

    if expected_cause:

        expected = normalize_cause(
            expected_cause
        )

        baseline_correct = (
            normalize_cause(
                baseline["predicted_cause"]
            ) == expected
        )

        memory_correct = (
            normalize_cause(
                memory["predicted_cause"]
            ) == expected
        )

    prediction_changed = (
        normalize_cause(
            baseline["predicted_cause"]
        )
        !=
        normalize_cause(
            memory["predicted_cause"]
        )
    )

    return {
        "order_id": order["order_id"],
        "product_name": order["product_name"],
        "batch_id": order["batch_id"],
        "complaint": complaint,
        "expected_cause": expected_cause,
        "baseline": baseline,
        "memory": memory,
        "baseline_correct": baseline_correct,
        "memory_correct": memory_correct,
        "prediction_changed": prediction_changed
    }


# ==========================================
# SAVE EXPERIMENT
# ==========================================

def save_evaluation(comparison):

    initialize_evaluation()

    baseline = comparison["baseline"]
    memory = comparison["memory"]

    baseline_correct = comparison[
        "baseline_correct"
    ]

    memory_correct = comparison[
        "memory_correct"
    ]

    with get_connection() as conn:

        cursor = conn.execute("""
            INSERT INTO memory_evaluations (
                order_id,
                product_name,
                batch_id,
                complaint,
                expected_cause,
                baseline_cause,
                memory_cause,
                baseline_correct,
                memory_correct,
                baseline_time,
                memory_time,
                memories_retrieved,
                baseline_result,
                memory_result
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?
            )
        """, (
            comparison["order_id"],
            comparison["product_name"],
            comparison["batch_id"],
            comparison["complaint"],
            comparison["expected_cause"],
            baseline["predicted_cause"],
            memory["predicted_cause"],
            (
                int(baseline_correct)
                if baseline_correct is not None
                else None
            ),
            (
                int(memory_correct)
                if memory_correct is not None
                else None
            ),
            baseline["response_time"],
            memory["response_time"],
            memory["memory_count"],
            json.dumps(
                baseline["result"],
                default=str
            ),
            json.dumps(
                memory["result"],
                default=str
            )
        ))

        conn.commit()

        return cursor.lastrowid


# ==========================================
# GET EVALUATION HISTORY
# ==========================================

def get_evaluation_history():

    initialize_evaluation()

    with get_connection() as conn:

        return pd.read_sql_query(
            """
            SELECT *
            FROM memory_evaluations
            ORDER BY evaluation_id DESC
            """,
            conn
        )


# ==========================================
# CALCULATE PERFORMANCE METRICS
# ==========================================

def get_evaluation_metrics():

    history = get_evaluation_history()

    # Avoid counting repeated tests as
    # independent evaluation cases.

    unique_cases = history.drop_duplicates(
        subset=["order_id", "complaint"],
        keep="first"
    )

    labeled = unique_cases.dropna(
        subset=[
            "baseline_correct",
            "memory_correct"
        ]
    )

    baseline_accuracy = None
    memory_accuracy = None
    improvement = None

    if not labeled.empty:

        baseline_accuracy = round(
            labeled["baseline_correct"].mean()
            * 100,
            2
        )

        memory_accuracy = round(
            labeled["memory_correct"].mean()
            * 100,
            2
        )

        improvement = round(
            memory_accuracy - baseline_accuracy,
            2
        )

    return {
        "total_experiments": len(history),
        "unique_cases": len(unique_cases),
        "labeled_cases": len(labeled),
        "baseline_accuracy": baseline_accuracy,
        "memory_accuracy": memory_accuracy,
        "improvement": improvement,
        "average_baseline_time": (
            round(
                history["baseline_time"].mean(),
                2
            )
            if not history.empty else 0
        ),
        "average_memory_time": (
            round(
                history["memory_time"].mean(),
                2
            )
            if not history.empty else 0
        ),
        "total_memories_retrieved": (
            int(
                history["memories_retrieved"].sum()
            )
            if not history.empty else 0
        )
    }


# ==========================================
# INITIALIZATION TEST
# ==========================================

if __name__ == "__main__":

    initialize_evaluation()

    print("=" * 55)
    print("ReturnShield AI - Memory Evaluation Engine")
    print("=" * 55)

    print("Evaluation database initialized.")

    metrics = get_evaluation_metrics()

    print(
        "Existing experiments:",
        metrics["total_experiments"]
    )

    print("Memory evaluation engine ready.")
