# ==============================================================================
# SECTION 1: IMPORTS & FASTAPI INITIALIZATION
# - FastAPI: Lightweight web framework for defining HTTP routes and serving JSON.
# - HTMLResponse: Tells FastAPI to return raw HTML instead of JSON on GET /.
# - BaseModel (Pydantic): Validates incoming JSON request payloads automatically.
# - ollama: Official Python client for communicating with the local Ollama server.
# ==============================================================================
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import ollama

app = FastAPI()


# ==============================================================================
# SECTION 2: APPLE SILICON M3 PRO METAL GPU CONFIGURATION
# - num_gpu (999): Forces Ollama to offload all transformer layers onto the
#   Apple Silicon Metal GPU instead of splitting across CPU cores.
# - num_ctx (8192): Allocates an 8,192-token KV-cache context window.
# - num_batch (512): Processes prompt tokens in batches of 512 for fast prefill.
# - temperature (0.4): Balances deterministic accuracy with natural phrasing.
# - use_mmap (True): Memory-maps model weights from SSD into unified RAM for
#   instant loading and lower memory overhead.
# ==============================================================================
MAC_GPU_OPTIONS = {
    "num_gpu": 999,
    "num_ctx": 8192,
    "num_batch": 512,
    "temperature": 0.4,
    "use_mmap": True,
}


# ==============================================================================
# SECTION 3: PYDANTIC REQUEST SCHEMA
# - Validates the JSON body sent by the browser to POST /chat.
# - `message` is required; `model` defaults to "qwen3.5:9b"; `history` defaults
#   to an empty list storing previous user/assistant turns.
# ==============================================================================
class ChatRequest(BaseModel):
    message: str
    model: str = "qwen3.5:9b"
    history: list = []


# ==============================================================================
# SECTION 4: SINGLE-PAGE FRONTEND UI (HTML + CSS + VANILLA JS)
# - Self-contained web interface served directly from Python (no React/Node).
# - Maintains an in-memory `history` array in the browser, lets you switch
#   between local Ollama models, clears the chat on demand, and uses
#   `div.textContent` to safely render replies without HTML/XSS injection.
# ==============================================================================
HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Ajit GPT (Local)</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, sans-serif; max-width: 720px; margin: 32px auto; padding: 0 16px; color: #111; }
    .top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 8px; }
    select, button { padding: 7px 12px; font-size: 14px; border: 1px solid #ccc; border-radius: 6px; background: #fff; cursor: pointer; }
    #chat { border: 1px solid #ccc; border-radius: 8px; padding: 14px; height: 440px; overflow-y: auto; margin-bottom: 12px; background: #fafafa; }
    .msg { margin: 10px 0; padding: 10px 12px; border-radius: 6px; white-space: pre-wrap; line-height: 1.5; }
    .user { background: #e8f0fe; text-align: right; }
    .bot { background: #fff; border: 1px solid #e5e7eb; }
    form { display: flex; gap: 8px; }
    input { flex: 1; padding: 10px; font-size: 15px; border: 1px solid #ccc; border-radius: 6px; }
  </style>
</head>
<body>
  <div class="top">
    <h3 style="margin:0;">Ajit GPT</h3>
    <div>
      <select id="model">
        <option value="qwen3.5:9b">qwen3.5:9b</option>
        <option value="qwen2.5:3b">qwen2.5:3b</option>
        <option value="gemma4:12b">gemma4:12b</option>
      </select>
      <button type="button" onclick="clearChat()">Clear</button>
    </div>
  </div>
  <div id="chat"></div>
  <form id="form">
    <input id="input" placeholder="Ask anything..." required />
    <button type="submit">Send</button>
  </form>
  <script>
    let history = [];
    const chat = document.getElementById("chat"), form = document.getElementById("form");
    const input = document.getElementById("input"), modelSel = document.getElementById("model");
    function clearChat() { history = []; chat.innerHTML = ""; }
    function addMsg(text, cls) {
      const div = document.createElement("div");
      div.className = "msg " + cls;
      div.textContent = text;
      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
      return div;
    }
    form.onsubmit = async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      addMsg(text, "user");
      input.value = "";
      const botDiv = addMsg("Thinking...", "bot");
      const res = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, model: modelSel.value, history })
      });
      const data = await res.json();
      history.push({ role: "user", content: text }, { role: "assistant", content: data.reply });
      botDiv.textContent = data.reply;
      chat.scrollTop = chat.scrollHeight;
    };
  </script>
</body>
</html>"""


# ==============================================================================
# SECTION 5: WEB UI & INFERENCE ENDPOINTS (GET / AND POST /chat)
# - GET /: Serves the embedded HTML_PAGE when you open http://127.0.0.1:8000.
# - POST /chat:
#   1. Prepends a concise system prompt to guide model behavior.
#   2. Slices `req.history[-12:]` (last 6 user/assistant exchanges) to prevent
#      unbounded context growth while preserving multi-turn memory.
#   3. Appends the current user prompt and calls `ollama.chat()` with
#      `keep_alive="15m"` so the model stays warm in unified GPU memory.
# ==============================================================================
@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE

@app.post("/chat")
def chat_endpoint(req: ChatRequest):
    msgs = [{"role": "system", "content": "You are Ajit GPT, a concise and accurate AI assistant."}]
    msgs.extend(req.history[-12:])
    msgs.append({"role": "user", "content": req.message})
    res = ollama.chat(model=req.model, messages=msgs, options=MAC_GPU_OPTIONS, keep_alive="15m")
    return {"reply": res["message"]["content"]}
