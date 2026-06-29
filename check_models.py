"""Run this to see exactly which embedding models your API key supports."""
import google.generativeai as genai

genai.configure(api_key="AIzaSyCkx7lee341oho177q2_S0tRV3_lejVles")

print("Available embedding models:")
for m in genai.list_models():
    if "embed" in m.name.lower() or "Embed" in str(m.supported_generation_methods):
        print(f"  name={m.name}  methods={m.supported_generation_methods}")
