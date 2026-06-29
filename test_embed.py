import google.generativeai as genai

genai.configure(api_key="AQ.Ab8RN6Jpvh6nKjRWHI9JZ3vwZ_HPfshIckzSBPAP6MoUIDSq_Q")

r = genai.embed_content(
    model="models/gemini-embedding-001",
    content="hello world",
    task_type="retrieval_query",
)

dim = len(r["embedding"])
print(f"Embedding OK — dim={dim}")
print("Ready to start server!")
