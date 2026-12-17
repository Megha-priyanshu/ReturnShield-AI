
import json
import time
from pathlib import Path

import pandas as pd

from database import (
    initialize_database,
    get_table,
    get_order
)

from evaluation import (
    compare_memory,
    normalize_cause
)


# ==========================================
# CONFIGURATION
# ==========================================

DATA_DIR = Path(__file__).resolve().parent / "data"

DATA_DIR.mkdir(exist_ok=True)

BENCHMARK_FILE = DATA_DIR / "benchmark_cases.csv"

RESULTS_FILE = DATA_DIR / "benchmark_results.csv"

SUMMARY_FILE = DATA_DIR / "benchmark_summary.json"

MAX_CASES = 20


# ==========================================
# SYNTHETIC TEST SCENARIOS
# ==========================================

SCENARIOS = {

    "Manufacturing Defect": [
        "The product stopped functioning during "
        "normal use shortly after purchase.",

        "The device repeatedly fails even when "
        "used according to the instructions.",

        "The product has an internal functional "
        "problem that appeared during initial use."
    ],

    "Packaging Failure": [
        "The shipping carton was intact, but the "
        "product inside was damaged and had "
        "insufficient protective cushioning.",

        "The product arrived damaged because it "
        "was moving freely inside the package.",

        "The outer box was undamaged, but the "
        "internal protective material was missing."
    ],

    "Logistics Damage": [
        "The parcel arrived with a crushed outer "
        "box and the product inside was damaged.",

        "The package appeared to have been "
        "exposed to water during transportation.",

        "The shipping carton was visibly damaged "
        "when the delivery arrived."
    ],

    "Warehouse Error": [
        "The product inside the package does not "
        "match the item listed in my order.",

        "I received a different product variant "
        "from the one I purchased.",

        "The package label matches my order, "
        "but the item inside is incorrect."
    ],

    "Confirmed Return Abuse": [
        "The customer requests a refund claiming "
        "the item does not function correctly.",

        "The customer reports that the product "
        "is defective and requests a replacement.",

        "The customer requests a return because "
        "the item allegedly stopped working."
    ],

    "No Defect Found": [
        "The customer reports inconsistent "
        "performance during normal use.",

        "The customer believes the product is "
        "not functioning as expected.",

        "The customer requests a return due "
        "to an unspecified performance issue."
    ]
}


# ==========================================
# GENERATE HELD-OUT BENCHMARK CASES
# ==========================================

def generate_benchmark_cases(max_cases=MAX_CASES):

    initialize_database()

    orders = get_table("orders")

    returns = get_table("returns")

    investigations = get_table("investigations")

    excluded_ids = set(
        returns["order_id"].astype(str)
    )

    if "order_id" in investigations.columns:

        excluded_ids.update(
            investigations["order_id"].astype(str)
        )

    available = orders[
        ~orders["order_id"].astype(str).isin(
            excluded_ids
        )
    ].copy()

    cases = []

    used_orders = set()

    # Balance test cases across root causes.

    for round_number in range(max_cases):

        added = False

        for cause, complaints in SCENARIOS.items():

            if len(cases) >= max_cases:
                break

            historical = returns[
                returns["verified_cause"] == cause
            ]

            matching_batches = set(
                historical["batch_id"]
            )

            matching_products = set(
                historical["product_name"]
            )

            candidates = available[
                available["batch_id"].isin(
                    matching_batches
                )
                &
                available["product_name"].isin(
                    matching_products
                )
                &
                ~available["order_id"].isin(
                    used_orders
                )
            ]

            if candidates.empty:
                continue

            order = candidates.iloc[0]

            used_orders.add(order["order_id"])

            complaint = complaints[
                round_number % len(complaints)
            ]

            cases.append({
                "case_id": f"T{len(cases)+1:03d}",
                "order_id": order["order_id"],
                "product_name": order["product_name"],
                "batch_id": order["batch_id"],
                "complaint": complaint,
                "expected_cause": cause,
                "label_source": (
                    "Synthetic simulated outcome"
                )
            })

            added = True

        if len(cases) >= max_cases or not added:
            break

    benchmark = pd.DataFrame(cases)

    if benchmark.empty:

        raise ValueError(
            "No eligible held-out orders found."
        )

    benchmark.to_csv(
        BENCHMARK_FILE,
        index=False
    )

    return benchmark


# ==========================================
# RUN BENCHMARK
# ==========================================

def run_benchmark(
    max_cases=MAX_CASES,
    progress_callback=None
):

    if BENCHMARK_FILE.exists():

        cases = pd.read_csv(BENCHMARK_FILE)

    else:

        cases = generate_benchmark_cases(
            max_cases
        )

    cases = cases.head(max_cases)

    results = []

    # Resume previously completed cases.

    if RESULTS_FILE.exists():

        previous = pd.read_csv(RESULTS_FILE)

        if not previous.empty:

            results = previous.to_dict(
                orient="records"
            )

    completed_ids = {
        str(record["case_id"])
        for record in results
    }

    total = len(cases)

    for index, case in enumerate(
        cases.to_dict(orient="records"),
        start=1
    ):

        case_id = case["case_id"]

        if case_id in completed_ids:

            if progress_callback:

                progress_callback(
                    index,
                    total,
                    f"{case_id}: Already completed"
                )

            continue

        try:

            order = get_order(case["order_id"])

            if not order:

                raise ValueError(
                    "Order not found."
                )

            comparison = compare_memory(
                order,
                case["complaint"],
                case["expected_cause"]
            )

            baseline = comparison["baseline"]

            memory = comparison["memory"]

            baseline_cause = baseline[
                "predicted_cause"
            ]

            memory_cause = memory[
                "predicted_cause"
            ]

            expected = normalize_cause(
                case["expected_cause"]
            )

            baseline_correct = int(
                normalize_cause(baseline_cause)
                == expected
            )

            memory_correct = int(
                normalize_cause(memory_cause)
                == expected
            )

            abuse_label = normalize_cause(
                "Confirmed Return Abuse"
            )

            baseline_false_abuse = int(
                normalize_cause(baseline_cause)
                == abuse_label
                and expected != abuse_label
            )

            memory_false_abuse = int(
                normalize_cause(memory_cause)
                == abuse_label
                and expected != abuse_label
            )

            record = {

                "case_id": case_id,

                "order_id": case["order_id"],

                "product_name": case["product_name"],

                "batch_id": case["batch_id"],

                "complaint": case["complaint"],

                "expected_cause": case[
                    "expected_cause"
                ],

                "baseline_cause": baseline_cause,

                "memory_cause": memory_cause,

                "baseline_correct": baseline_correct,

                "memory_correct": memory_correct,

                "baseline_false_abuse":
                    baseline_false_abuse,

                "memory_false_abuse":
                    memory_false_abuse,

                "corrected_by_memory": int(
                    baseline_correct == 0
                    and memory_correct == 1
                ),

                "regressed_with_memory": int(
                    baseline_correct == 1
                    and memory_correct == 0
                ),

                "baseline_time": baseline[
                    "response_time"
                ],

                "memory_time": memory[
                    "response_time"
                ],

                "memories_retrieved": memory[
                    "memory_count"
                ]
            }

            results.append(record)

            completed_ids.add(case_id)

            pd.DataFrame(results).to_csv(
                RESULTS_FILE,
                index=False
            )

            message = (
                f"{case_id}: "
                f"OFF={baseline_cause} | "
                f"ON={memory_cause}"
            )

            print(
                f"[{index}/{total}] {message}"
            )

            if progress_callback:

                progress_callback(
                    index,
                    total,
                    message
                )

            time.sleep(2)

        except Exception as e:

            message = (
                f"{case_id}: Failed "
                f"({type(e).__name__})"
            )

            print(message)

            if progress_callback:

                progress_callback(
                    index,
                    total,
                    message
                )

            time.sleep(5)

    return pd.DataFrame(results)


# ==========================================
# CALCULATE BENCHMARK METRICS
# ==========================================

def calculate_benchmark_metrics(results):

    if results.empty:

        return {}

    results = results.drop_duplicates(
        subset="case_id",
        keep="last"
    )

    baseline_accuracy = round(
        results["baseline_correct"].mean() * 100,
        2
    )

    memory_accuracy = round(
        results["memory_correct"].mean() * 100,
        2
    )

    non_abuse_cases = int(
        (
            results["expected_cause"]
            != "Confirmed Return Abuse"
        ).sum()
    )

    baseline_false_abuse = int(
        results["baseline_false_abuse"].sum()
    )

    memory_false_abuse = int(
        results["memory_false_abuse"].sum()
    )

    metrics = {

        "total_cases": len(results),

        "baseline_accuracy": baseline_accuracy,

        "memory_accuracy": memory_accuracy,

        "accuracy_improvement_pp": round(
            memory_accuracy - baseline_accuracy,
            2
        ),

        "baseline_correct": int(
            results["baseline_correct"].sum()
        ),

        "memory_correct": int(
            results["memory_correct"].sum()
        ),

        "non_abuse_cases": non_abuse_cases,

        "baseline_false_abuse":
            baseline_false_abuse,

        "memory_false_abuse":
            memory_false_abuse,

        "baseline_false_abuse_rate": (
            round(
                baseline_false_abuse
                / non_abuse_cases * 100,
                2
            )
            if non_abuse_cases else None
        ),

        "memory_false_abuse_rate": (
            round(
                memory_false_abuse
                / non_abuse_cases * 100,
                2
            )
            if non_abuse_cases else None
        ),

        "corrected_by_memory": int(
            results["corrected_by_memory"].sum()
        ),

        "regressed_with_memory": int(
            results["regressed_with_memory"].sum()
        ),

        "average_baseline_time": round(
            results["baseline_time"].mean(),
            2
        ),

        "average_memory_time": round(
            results["memory_time"].mean(),
            2
        ),

        "total_memories_retrieved": int(
            results["memories_retrieved"].sum()
        )
    }

    with open(
        SUMMARY_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metrics,
            file,
            indent=4
        )

    return metrics


# ==========================================
# LOAD SAVED BENCHMARK RESULTS
# ==========================================

def get_benchmark_results():

    if not RESULTS_FILE.exists():

        return pd.DataFrame()

    return pd.read_csv(RESULTS_FILE)


# ==========================================
# COMMAND LINE EXECUTION
# ==========================================

if __name__ == "__main__":

    print("=" * 60)
    print("ReturnShield AI - Automated Benchmark")
    print("=" * 60)

    if BENCHMARK_FILE.exists():

        cases = pd.read_csv(BENCHMARK_FILE)

    else:

        cases = generate_benchmark_cases()

    print("\nBenchmark cases:", len(cases))

    print("\nRoot cause distribution:")

    print(
        cases["expected_cause"].value_counts()
    )

    print("\nStarting benchmark...\n")

    results = run_benchmark()

    metrics = calculate_benchmark_metrics(
        results
    )

    print("\n" + "=" * 60)
    print("BENCHMARK SUMMARY")
    print("=" * 60)

    if metrics:

        for key, value in metrics.items():

            print(
                key.replace("_", " ").title(),
                ":",
                value
            )

        print(
            "\nResults saved to:",
            RESULTS_FILE
        )

        print(
            "Summary saved to:",
            SUMMARY_FILE
        )

    else:

        print(
            "No successful benchmark results."
        )
