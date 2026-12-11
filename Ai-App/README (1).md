# Ajit GPT — Local AI & GitHub RAG Studio (Apple Silicon M3 Pro)

Two lightweight **FastAPI + Ollama** web apps built for **100% local inference on Apple Silicon (M3 Pro 18 GB)** using Metal GPU acceleration.

## Project Structure

```text
Ai_GPT/
├── ajit-chatgpt.py          # Standalone Local ChatGPT (Port 8000)
├── ajit-chatgpt.md          # Documentation & source guide for ajit-chatgpt.py
├── ajit-chat-gpt-rag.py     # GitHub Repository RAG Studio (Port 8001)
├── ajit-chat-gpt-rag.md     # Documentation & source guide for ajit-chat-gpt-rag.py
├── README.md                # Project overview & quick-start guide
└── requirements.txt         # Pinned Python dependencies
```

## Architecture

```mermaid
flowchart LR
    User([Browser UI]) -->|HTTP POST| API[FastAPI Backend]
    API -->|Metal GPU Offload| Ollama[Ollama Runtime]
    subgraph Models [Local Ollama Models]
        LLM[qwen3.5:9b / qwen2.5:3b / gemma4:12b]
        EMB[nomic-embed-text:latest]
    end
    Ollama --> LLM
    Ollama --> EMB
    API -.->|GitHub API Sync| GH[(GitHub Repository)]
```

## Installed Local Ollama Models

| Model | Size | Role |
| :--- | :--- | :--- |
| `qwen3.5:9b` | 7.6 GB | Primary coding & reasoning LLM |
| `qwen2.5:3b` | 1.9 GB | Fast low-latency responses |
| `gemma4:12b` | 7.7 GB | Deep reasoning & vision tasks |
| `nomic-embed-text:latest` | 274 MB | 768-dim local embeddings for RAG |

## Quick Start

```bash
conda activate ai-env
pip install -r requirements.txt

# Terminal 1: Local ChatGPT
uvicorn ajit-chatgpt:app --host 127.0.0.1 --port 8000

# Terminal 2: GitHub RAG Studio
uvicorn ajit-chat-gpt-rag:app --host 127.0.0.1 --port 8001
```
