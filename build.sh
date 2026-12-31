#!/usr/bin/env bash
# ============================================================================
# AskDocs — Native Build Script for Render (Non-Docker fallback)
# ============================================================================
set -o errexit

echo ">>> Building Frontend Assets"
cd frontend
npm ci
npm run build
cd ..

echo ">>> Installing Python Backend Dependencies"
pip install --upgrade pip
pip install -r backend/requirements.txt

echo ">>> Pre-caching FastEmbed Model Weights"
cd backend
python -c "
try:
    from fastembed import TextEmbedding
    print('Downloading/caching BAAI/bge-small-en-v1.5...')
    TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='.fastembed_cache', threads=1, enable_cpu_mem_arena=False)
    print('Downloading/caching sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2...')
    TextEmbedding('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', cache_dir='.fastembed_cache', threads=1, enable_cpu_mem_arena=False)
    print('FastEmbed pre-caching complete!')
except Exception as e:
    print(f'Warning: FastEmbed pre-caching failed (will load at runtime or fallback to FakeEmbedder): {e}')
"
cd ..

echo ">>> Build Succeeded!"
