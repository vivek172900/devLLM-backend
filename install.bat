@echo off
echo ========================================
echo DevLLM Backend — Clean Install
echo ========================================

echo [1/4] Upgrading pip...
python -m pip install --upgrade pip

echo [2/4] Installing PyTorch (CPU) first...
pip install torch==2.4.1 --index-url https://download.pytorch.org/whl/cpu

echo [3/4] Installing all other dependencies...
pip install -r requirements.txt --no-deps --ignore-requires-python
pip install -r requirements.txt

echo [4/4] Verifying key imports...
python -c "from sentence_transformers import SentenceTransformer; print('sentence-transformers OK')"
python -c "from langchain_google_genai import ChatGoogleGenerativeAI; print('langchain-google-genai OK')"
python -c "from qdrant_client import AsyncQdrantClient; print('qdrant-client OK')"
python -c "from fastapi import FastAPI; print('fastapi OK')"

echo ========================================
echo Install complete! Run: uvicorn app.main:app --reload --port 8000
echo ========================================
pause
