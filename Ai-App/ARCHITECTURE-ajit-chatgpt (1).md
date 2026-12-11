# 🏗️ Architecture Guide — Ajit GPT (`ajit-chatgpt.py`)

`ajit-chatgpt.py` is a lightweight, zero-build, single-file local AI chat server built with **FastAPI** and **Ollama**, optimized for **Apple Silicon (M3 Pro 18 GB)** Metal GPU acceleration.

---

## 🧩 System Architecture

```mermaid
flowchart TD
    subgraph Client ["Browser Client - Single Page UI"]
        UI["HTML5 / CSS3 Chat Interface"]
        State["In-Memory JS Array: history"]
        UI <--> State
    end

    subgraph Server ["FastAPI Application - Port 8000"]
        GET["GET / - Serves HTML_PAGE"]
        POST["POST /chat - Validates ChatRequest"]
        Ctx["Context Window Slicer: history[-12:]"]
        POST --> Ctx
    end

    subgraph Runtime ["Ollama Local Inference Engine - Port 11434"]
        API["ollama.chat Client"]
        Opts["MAC_GPU_OPTIONS: num_gpu=999, num_ctx=8192"]
        Metal["Apple Silicon M3 Pro Metal GPU"]
        Models[("qwen3.5:9b / qwen2.5:3b / gemma4:12b")]
        API --> Opts --> Metal <--> Models
    end

    Client -->|"1. Initial Load"| GET
    Client -->|"2. JSON Payload"| POST
    Ctx -->|"3. System Prompt + Recent Turns"| API
    Models -->|"4. Generated Tokens"| Server
    Server -->|"5. JSON reply"| Client
```

---

## 🔄 End-to-End Request Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant User as User (Browser)
    participant DOM as Frontend JS (HTML_PAGE)
    participant API as FastAPI (/chat)
    participant Ollama as Ollama Runtime (Metal GPU)

    User->>DOM: Types prompt & clicks Send
    DOM->>DOM: Appends user bubble & "Thinking..." placeholder
    DOM->>API: POST /chat {message, model, history}
    API->>API: Validates payload via Pydantic (ChatRequest)
    API->>API: Builds messages [system] + history[-12:] + [user]
    API->>Ollama: ollama.chat(options=MAC_GPU_OPTIONS, keep_alive="15m")
    Ollama->>Ollama: Offloads all layers (num_gpu=999) to M3 Pro GPU
    Ollama-->>API: Returns assistant message dict
    API-->>DOM: HTTP 200 JSON {"reply": "..."}
    DOM->>DOM: Updates history[] & replaces "Thinking..." text
```

---

## 🧱 Layer-by-Layer Breakdown

### 1. Presentation Layer (Embedded Frontend)
* **Zero External Assets:** The entire UI (`HTML_PAGE`) is served directly from `GET /` as an `HTMLResponse`, removing the need for Node.js, React, or separate static file hosting.
* **Client-Side Session State:** Conversation memory lives strictly in a browser JavaScript array (`let history = []`). Refreshing the page or clicking **Clear** resets the session cleanly with zero server-side database overhead.
* **XSS-Safe Rendering:** Responses are injected using `div.textContent = data.reply`, ensuring model outputs containing `<script>` or HTML tags render safely as plain text.

### 2. Application Layer (FastAPI Backend)
* **Strict Schema Validation:** `ChatRequest(BaseModel)` enforces input types (`message: str`, `model: str`, `history: list`) before any inference begins.
* **Sliding Context Window (`req.history[-12:]`):** Limits forwarded conversation history to the last 12 messages (6 user/assistant turns) to keep prompt evaluation fast and prevent context overflow.
* **System Prompt Anchoring:** Prepends a concise system instruction on every request so model behavior stays consistent across multi-turn chats.

### 3. Inference Layer (Ollama + Apple Silicon Metal)
`MAC_GPU_OPTIONS` tunes Ollama specifically for unified memory on the M3 Pro:

| Parameter | Value | Architectural Purpose |
| :--- | :--- | :--- |
| `num_gpu` | `999` | Forces 100% of transformer layers onto the M3 Pro Metal GPU |
| `num_ctx` | `8192` | Allocates an 8K token KV-cache window in unified memory |
| `num_batch` | `512` | Maximizes prompt ingestion throughput on Apple Silicon |
| `temperature` | `0.4` | Balances deterministic accuracy with natural phrasing |
| `use_mmap` | `True` | Memory-maps model weights from SSD for near-instant startup |
| `keep_alive` | `"15m"` | Keeps loaded weights resident in unified RAM for 15 minutes between queries |

---

## 🎛️ Supported Local Models & Memory Footprint

| Model | Disk / RAM Footprint | Best Architectural Use Case |
| :--- | :--- | :--- |
| `qwen2.5:3b` | ~1.9 GB | Instant responses, lightweight Q&A, minimal memory pressure |
| `qwen3.5:9b` | ~7.6 GB | Default balanced model for coding, debugging, and reasoning |
| `gemma4:12b` | ~7.7 GB | Deep reasoning and complex multi-step analysis (fits comfortably in 18 GB unified RAM) |
