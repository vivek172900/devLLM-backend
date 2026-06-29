"""
Seed script — loads documents.json and queries.json from tests/sample_data/
Usage:
  python seed_data.py          — ingest all docs + run all queries
  python seed_data.py ingest   — ingest only
  python seed_data.py query    — run queries only
  python seed_data.py query Q1 — run a single query by ID
"""

import httpx
import json
import sys
import os

BASE = "http://127.0.0.1:8000/api/v1"
DATA_DIR = os.path.join(os.path.dirname(__file__), "tests", "sample_data")


def load_json(filename: str):
    path = os.path.join(DATA_DIR, filename)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ── Ingest ────────────────────────────────────────────────────────────────────

def ingest_documents():
    documents = load_json("documents.json")
    print(f"\n📥 Ingesting {len(documents)} documents into Qdrant...")
    print("-" * 60)

    success = 0
    failed = 0
    with httpx.Client(timeout=60) as client:
        for doc in documents:
            label = f"{doc['source_document']} [{doc['document_type']}]"
            print(f"  → {label}", end=" ... ")
            try:
                resp = client.post(f"{BASE}/ingest/document", json=doc)
                if resp.status_code == 201:
                    data = resp.json()
                    print(f"✅ {data['chunks_stored']} chunks")
                    success += 1
                else:
                    err = resp.json().get("detail", resp.text)[:80]
                    print(f"❌ {resp.status_code}: {err}")
                    failed += 1
            except Exception as e:
                print(f"❌ Exception: {e}")
                failed += 1

    print("-" * 60)
    print(f"  Result: {success} succeeded, {failed} failed\n")


# ── Graph ─────────────────────────────────────────────────────────────────────

GRAPH_DATA = {
    "nodes": [
        {"name": "PaymentService",     "node_type": "Service"},
        {"name": "OrderService",       "node_type": "Service"},
        {"name": "UserService",        "node_type": "Service"},
        {"name": "InventoryService",   "node_type": "Service"},
        {"name": "NotificationService","node_type": "Service"},
        {"name": "payments_db",        "node_type": "Database"},
        {"name": "orders_db",          "node_type": "Database"},
        {"name": "inventory_db",       "node_type": "Database"},
        {"name": "users_db",           "node_type": "Database"},
        {"name": "notifications_db",   "node_type": "Database"},
        {"name": "Redis",              "node_type": "Cache"},
        {"name": "RabbitMQ",           "node_type": "Queue"},
        {"name": "Kafka",              "node_type": "Queue"},
        {"name": "StripeAPI",          "node_type": "Service"},
        {"name": "SendGrid",           "node_type": "Service"},
        {"name": "Firebase",           "node_type": "Service"},
        {"name": "INC-2041",           "node_type": "Incident"},
        {"name": "INC-2089",           "node_type": "Incident"},
        {"name": "INC-2103",           "node_type": "Incident"},
    ],
    "edges": [
        {"source": "PaymentService",     "target": "payments_db",        "relationship": "depends_on"},
        {"source": "PaymentService",     "target": "Redis",              "relationship": "uses"},
        {"source": "PaymentService",     "target": "StripeAPI",          "relationship": "calls"},
        {"source": "PaymentService",     "target": "UserService",        "relationship": "calls"},
        {"source": "OrderService",       "target": "PaymentService",     "relationship": "calls"},
        {"source": "OrderService",       "target": "InventoryService",   "relationship": "calls"},
        {"source": "OrderService",       "target": "NotificationService","relationship": "calls"},
        {"source": "OrderService",       "target": "orders_db",          "relationship": "depends_on"},
        {"source": "OrderService",       "target": "RabbitMQ",           "relationship": "uses"},
        {"source": "UserService",        "target": "users_db",           "relationship": "depends_on"},
        {"source": "UserService",        "target": "Redis",              "relationship": "uses"},
        {"source": "InventoryService",   "target": "inventory_db",       "relationship": "depends_on"},
        {"source": "InventoryService",   "target": "Redis",              "relationship": "uses"},
        {"source": "InventoryService",   "target": "Kafka",              "relationship": "uses"},
        {"source": "NotificationService","target": "RabbitMQ",           "relationship": "uses"},
        {"source": "NotificationService","target": "Kafka",              "relationship": "uses"},
        {"source": "NotificationService","target": "SendGrid",           "relationship": "calls"},
        {"source": "NotificationService","target": "Firebase",           "relationship": "calls"},
        {"source": "NotificationService","target": "notifications_db",   "relationship": "depends_on"},
        {"source": "INC-2041",           "target": "PaymentService",     "relationship": "affects"},
        {"source": "INC-2041",           "target": "OrderService",       "relationship": "affects"},
        {"source": "INC-2089",           "target": "InventoryService",   "relationship": "affects"},
        {"source": "INC-2089",           "target": "OrderService",       "relationship": "affects"},
        {"source": "INC-2103",           "target": "NotificationService","relationship": "affects"},
    ],
}


def build_graph():
    print("🕸️  Building Neo4j knowledge graph...")
    with httpx.Client(timeout=30) as client:
        resp = client.post(f"{BASE}/graph/build", json=GRAPH_DATA)
        if resp.status_code == 201:
            data = resp.json()
            print(f"  ✅ {data['nodes_created']} nodes, {data['edges_created']} edges created\n")
        else:
            print(f"  ❌ {resp.status_code}: {resp.text[:100]}\n")


# ── Query ─────────────────────────────────────────────────────────────────────

def run_queries(filter_id: str | None = None):
    queries = load_json("queries.json")

    if filter_id:
        queries = [q for q in queries if q["id"] == filter_id]
        if not queries:
            print(f"❌ No query with id='{filter_id}' found in queries.json")
            return

    print(f"\n🔍 Running {len(queries)} queries...")
    print("=" * 60)

    with httpx.Client(timeout=120) as client:
        for q in queries:
            print(f"\n[{q['id']}] {q['description']}")
            print(f"  Q: {q['question']}")
            print(f"  Filter: service={q.get('service_filter')} | types={q.get('document_types')}")

            payload = {
                "question": q["question"],
                "top_k": 8,
            }
            if q.get("service_filter"):
                payload["service_filter"] = q["service_filter"]
            if q.get("document_types"):
                payload["document_types"] = q["document_types"]

            try:
                resp = client.post(f"{BASE}/query/", json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    print(f"\n  Root Cause     : {data.get('root_cause', 'N/A')}")
                    print(f"  Affected Svcs  : {data.get('affected_services', [])}")
                    print(f"  Sources used   : {len(data.get('sources', []))}")
                    print(f"  Trace ID       : {data.get('trace_id', '')[:8]}...")
                    print(f"\n  Answer (excerpt):")
                    answer = data.get("answer", "")
                    for line in answer[:400].split("\n"):
                        print(f"    {line}")
                    if len(answer) > 400:
                        print("    ...")
                else:
                    err = resp.json().get("detail", resp.text)[:120]
                    print(f"  ❌ {resp.status_code}: {err}")
            except Exception as e:
                print(f"  ❌ Exception: {e}")

            print("-" * 60)


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    args = sys.argv[1:]
    mode = args[0] if args else "all"
    query_id = args[1] if len(args) > 1 else None

    print("🚀 DevLLM Seed & Test Script")
    print("=" * 60)

    if mode in ("all", "ingest"):
        ingest_documents()
        build_graph()

    if mode in ("all", "query"):
        run_queries(filter_id=query_id)

    print("\n✅ Done! API docs: http://127.0.0.1:8000/docs")
