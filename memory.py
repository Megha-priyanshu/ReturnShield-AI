
import os
from pathlib import Path
from dotenv import load_dotenv
from hindsight_client import Hindsight

from database import (
    get_connection,
    initialize_database
)

# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

BANK_ID = os.getenv(
    "HINDSIGHT_BANK_ID", "returnshield"
)

client = Hindsight(
    base_url=os.environ["HINDSIGHT_API_URL"],
    api_key=os.environ["HINDSIGHT_API_KEY"],
    timeout=120.0
)

# ==========================================
# MEMORY ACTIVITY LOGGING
# ==========================================

def log_memory(operation, details, status):

    with get_connection() as conn:

        conn.execute(
            """
            INSERT INTO memory_logs
            (operation, details, status)
            VALUES (?, ?, ?)
            """,
            (operation, details, status)
        )

        conn.commit()


# ==========================================
# RETAIN: STORE VERIFIED EXPERIENCES
# ==========================================

def retain_memory(
    content,
    context="Verified return investigation",
    document_id=None
):

    try:

        response = client.retain(
            bank_id=BANK_ID,
            content=content,
            context=context,
            document_id=document_id,
            retain_async=False
        )

        if getattr(response, "success", True) is False:
            raise RuntimeError("Retain was unsuccessful")

        log_memory(
            "RETAIN",
            content,
            "Success"
        )

        return response

    except Exception as e:

        log_memory(
            "RETAIN",
            type(e).__name__,
            "Failed"
        )

        raise


# ==========================================
# RECALL: RETRIEVE HISTORICAL EXPERIENCES
# ==========================================

def recall_memory(query):

    try:

        response = client.recall(
            bank_id=BANK_ID,
            query=query,
            max_tokens=4096,
            budget="mid"
        )

        memories = [
            memory.text
            for memory in response.results
        ]

        log_memory(
            "RECALL",
            f"{query} | Retrieved {len(memories)} memories",
            "Success"
        )

        return memories

    except Exception as e:

        log_memory(
            "RECALL",
            type(e).__name__,
            "Failed"
        )

        raise


# ==========================================
# REFLECT: REASON USING EXPERIENCES
# ==========================================

def reflect_memory(query):

    try:

        response = client.reflect(
            bank_id=BANK_ID,
            query=query
        )

        log_memory(
            "REFLECT",
            query,
            "Success"
        )

        return response.text

    except Exception as e:

        log_memory(
            "REFLECT",
            type(e).__name__,
            "Failed"
        )

        raise


# ==========================================
# CONNECTION TEST
# ==========================================

if __name__ == "__main__":

    initialize_database()

    print("=" * 50)
    print("ReturnShield AI - Hindsight Test")
    print("=" * 50)

    print("\nTesting memory retrieval...")

    memories = recall_memory(
        "Verified e-commerce return investigations"
    )

    print("\nHindsight connected successfully!")

    print(
        f"Existing memories retrieved: {len(memories)}"
    )

    for memory in memories:
        print("-", memory)

    print("\nConnection test completed!")
    
    client.close()
