
from memory import (
    retain_memory,
    recall_memory,
    reflect_memory
)

from database import (
    initialize_database,
    get_table
)

initialize_database()

# Use an actual record from our synthetic dataset

returns = get_table("returns")

record = returns[
    returns["batch_id"] == "B101"
].iloc[0]

content = f"""
Synthetic historical return investigation.

Return ID: {record['return_id']}
Product: {record['product_name']}
Batch: {record['batch_id']}
Supplier: {record['supplier_id']}

Customer complaint:
{record['complaint']}

Initial investigation assumption:
{record['initial_cause']}

Verified root cause:
{record['verified_cause']}

Verified investigation evidence:
{record['investigation_evidence']}

The verified outcome supersedes the initial
assumption for this investigation.

Recommended preventive action:
Inspect remaining units from the affected batch
before dispatch. Do not automatically apply this
finding to other manufacturing batches.
"""

print("=" * 50)
print("STEP 1: RETAIN")
print("=" * 50)

retain_memory(
    content=content,
    document_id=f"historical-{record['return_id']}"
)

print("Verified investigation stored successfully!")

print("\n" + "=" * 50)
print("STEP 2: RECALL")
print("=" * 50)

memories = recall_memory(
    "What verified defects were discovered in "
    "wireless headphones from batch B101?"
)

print(f"Retrieved {len(memories)} memories:\n")

for i, memory in enumerate(memories, start=1):

    print(f"Memory {i}:")
    print(memory)
    print()

print("\n" + "=" * 50)
print("STEP 3: REFLECT")
print("=" * 50)

answer = reflect_memory(
    "A warehouse is preparing to dispatch "
    "20 wireless headphones from batch B101. "
    "Based only on verified historical evidence, "
    "what action should the warehouse take? "
    "Explain the root cause, relevant evidence "
    "and recommended preventive action. "
    "If evidence is insufficient, say so."
)

print(answer)

print("\nHindsight memory test completed!")

from memory import client

client.close()
