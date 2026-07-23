"""
Gemini API Key Test
Tests generation, embedding, and asks a real SRE question.
Run: python test_gemini.py
"""

import google.generativeai as genai
import os

# ── Load key from environment or .env ─────────────────────────────────────────
def load_env_key():
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key

    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path):
        return None

    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip()
    return None

API_KEY = load_env_key()
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY not found in .env")

print(f"Using API key: {API_KEY[:12]}...{API_KEY[-4:]}")
genai.configure(api_key=API_KEY)

# ── Test 1: List available models ─────────────────────────────────────────────
print("\n[1] Listing available models...")
try:
    models = list(genai.list_models())
    gen_models = [m.name for m in models if "generateContent" in m.supported_generation_methods]
    emb_models = [m.name for m in models if "embedContent" in m.supported_generation_methods]
    print(f"    Generation models : {gen_models[:3]}")
    print(f"    Embedding models  : {emb_models[:3]}")
    print("    PASS")
except Exception as e:
    print(f"    FAIL: {e}")

# ── Test 2: Text generation ───────────────────────────────────────────────────
print("\n[2] Testing text generation (gemini-2.5-flash)...")
try:
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content("Reply with exactly: GENERATION_OK")
    print(f"    Response : {response.text.strip()}")
    print("    PASS")
except Exception as e:
    print(f"    FAIL: {e}")

# ── Test 3: Embedding ─────────────────────────────────────────────────────────
print("\n[3] Testing embedding (gemini-embedding-001)...")
try:
    result = genai.embed_content(
        model="models/gemini-embedding-001",
        content="PaymentService Redis connection pool exhausted",
        task_type="retrieval_query",
    )
    dim = len(result["embedding"])
    print(f"    Embedding dim : {dim}")
    print("    PASS")
except Exception as e:
    print(f"    FAIL: {e}")

# ── Test 4: Real SRE question ─────────────────────────────────────────────────
print("\n[4] Asking a real SRE question...")
QUESTION = """
You are an SRE expert. A microservice called PaymentService is returning HTTP 503 errors
under high load. The service uses Redis for idempotency key caching with a connection pool
of 100 connections. Traffic peaks at 600 RPS.

Please answer:
1. What is the most likely root cause?
2. What is the immediate fix?
3. What is the long-term solution?

Be concise — max 150 words.
"""
try:
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(QUESTION)
    answer = response.text.strip()
    print("\n    ── Gemini Answer ──────────────────────────────────")
    for line in answer.split("\n"):
        print(f"    {line}")
    print("    ───────────────────────────────────────────────────")
    print("    PASS")
except Exception as e:
    print(f"    FAIL: {e}")

# ── Summary ───────────────────────────────────────────────────────────────────
print("\n" + "=" * 50)
print("All tests complete.")
print("If all PASS → run: uvicorn app.main:app --reload --port 8000")
print("Then seed  → run: python seed_data.py")
