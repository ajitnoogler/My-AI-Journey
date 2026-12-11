# 🏗️ Architecture Guide — Ajit GPT (`ajit-chatgpt.py`)

A technical deep-dive into the system design, request lifecycle, state management, and Apple Silicon Metal GPU optimization powering the standalone local ChatGPT application (`ajit-chatgpt.py`).

---

## 1. High-Level System Architecture

`ajit-chatgpt.py` uses a **single-file, zero-database client-server architecture**. All UI rendering, API routing, and LLM orchestration run locally on `127.0.0.1:8000`, communicating directly with the local Ollama daemon (`127.0.0.1:11434`).

```mermaid
flowchart TD
    subgraph Client [Browser Client - Single Page UI]
        UI[HTML5 / CSS3 Chat Interface]
        State[In-Memory JS Array: history]
        UI <--> State
    end

    subgraph Server [FastAPI Application - Port 8000]
        GET[GET / -> Serves HTML_PAGE]
        POST[POST /chat -> Validates ChatRequest]
        Ctx[Context Window Slicer: history -12:]
        POST --> Ctx
    end

    subgraph Runtime [Ollama Local Inference Engine - Port 11434]
        API[ollama.chat Client]
        Opts[MAC_GPU_OPTIONS: num_gpu=999, num_ctx=8192]
        Metal[Apple Silicon M3 Pro Metal GPU]
        Models[(qwen3.5:9b | qwen2.5:3b | gemma4:12b)]
        API --> Opts --> Metal <--> Models
    end

    Client -->|1. Initial Load| GET
    Client -->|2. JSON Payload| POST
    Ctx -->|3. System Prompt + Recent Turns| API
    Models -->|4. Generated Tokens| Server
    Server -->|5. JSON reply| Client
```

---

## 2. End-to-End Request Lifecycle

Every message sent from the browser follows a synchronous 6-step execution pipeline:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Browser as Browser JS (history[])
    participant FastAPI as FastAPI (/chat)
    participant Ollama as Ollama Runtime
    participant GPU as M3 Pro Metal GPU

    User->>Browser: Types prompt & selects model
    Browser->>FastAPI: POST /chat {message, model, history}
    Note over FastAPI: Validates payload via Pydantic ChatRequest
    FastAPI->>FastAPI: Prepend system prompt + slice last 12 turns
    FastAPI->>Ollama: ollama.chat(model, messages, MAC_GPU_OPTIONS)
    Ollama->>GPU: Offload all transformer layers (num_gpu=999)
    GPU-->>Ollama: Autoregressive token generation
    Ollama-->>FastAPI: Return assistant response dict
    FastAPI-->>Browser: 200 OK {"reply": "..."}
    Browser->>Browser: Append user & assistant turns to history[]
    Browser-->>User: Render formatted response bubble
```

---

## 3. Core Architectural Layers

### A. Presentation Layer (Embedded Frontend)
* **Zero Build Step:** The entire HTML, CSS, and Vanilla JavaScript frontend is stored inside the `HTML_PAGE` Python string and served via `HTMLResponse` on `GET /`.
* **Client-Side Conversation Memory:** Conversation state lives exclusively in the browser's `let history = []` array. Refreshing the page or clicking **Clear** resets the session without leaving disk artifacts.
* **XSS-Safe Rendering:** Messages are injected using `div.textContent` rather than `innerHTML`, preventing script injection from model outputs.

### B. Application & Orchestration Layer (FastAPI)
* **Schema Enforcement:** `ChatRequest(BaseModel)` enforces strict typing on incoming JSON payloads (`message: str`, `model: str`, `history: list`).
* **Sliding Window Context Management:** To prevent context overflow and keep latency low, the backend slices `req.history[-12:]` (retaining the last 6 user-assistant exchanges) and prepends a deterministic system instruction (`"You are Ajit GPT, a concise and accurate AI assistant."`).

### C. Inference & Hardware Layer (Ollama + Apple Silicon)
`MAC_GPU_OPTIONS` tunes Ollama specifically for unified memory on Apple Silicon (M3 Pro 18 GB):

| Parameter | Value | Architectural Purpose |
| :--- | :--- | :--- |
| `num_gpu` | `999` | Forces 100% of transformer layers onto the M3 Pro Metal GPU, avoiding slow CPU fallback. |
| `num_ctx` | `8192` | Allocates an 8K token KV-cache window in unified memory for multi-turn coherence. |
| `num_batch` | `512` | Optimizes prompt evaluation throughput during prefill. |
| `temperature` | `0.4` | Balances deterministic coding accuracy with natural phrasing. |
| `use_mmap` | `True` | Memory-maps model weights directly from SSD to unified RAM for near-instant model switching. |
| `keep_alive` | `"15m"` | Keeps the active model resident in GPU memory for 15 minutes between prompts to eliminate cold-start reloads. |

---

## 4. Model Routing Trade-offs

The UI dropdown lets you hot-swap models per request without restarting FastAPI:

| Model | Memory Footprint | Best Architectural Use Case |
| :--- | :--- | :--- |
| **`qwen2.5:3b`** | ~1.9 GB | Ultra-fast draft responses, quick syntax checks, low power draw. |
| **`qwen3.5:9b`** | ~7.6 GB | Default workhorse for Python/DevOps coding, debugging, and structured reasoning. |
| **`gemma4:12b`** | ~7.7 GB | Deep architectural analysis and complex multi-step synthesis. |
