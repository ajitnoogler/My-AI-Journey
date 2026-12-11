# ==============================================================================
# SECTION 1: IMPORTS & DEPENDENCIES
# - Standard library: getpass (secure token input), io (in-memory PDF bytes),
#   os (environment variables), quote (URL-encoding file paths with spaces).
# - Web framework: FastAPI & HTMLResponse serve the UI and JSON API endpoints;
#   BaseModel enforces strict request schema validation.
# - RAG & AI stack: PdfReader parses PDFs, requests fetches GitHub files,
#   numpy handles fast vectorized cosine similarity, and ollama runs local models.
# ==============================================================================
import getpass
import io
import os
from urllib.parse import quote
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from pypdf import PdfReader
import requests
import numpy as np
import ollama

app = FastAPI()


# ==============================================================================
# SECTION 2: REPOSITORY & APPLE SILICON GPU CONFIGURATION
# - Sets default GitHub repository, branch, and local 768-dim embedding model.
# - MAC_GPU_OPTIONS forces Ollama to offload all model layers (num_gpu=999)
#   to the Apple Silicon M3 Pro Metal GPU with an 8,192-token context window
#   and low temperature (0.2) to keep RAG answers factual and grounded.
# ==============================================================================
REPO = "ajitnoogler/My-AI-Journey"
BRANCH = "main"
EMBED_MODEL = "nomic-embed-text:latest"

MAC_GPU_OPTIONS = {
    "num_gpu": 999,
    "num_ctx": 8192,
    "num_batch": 512,
    "temperature": 0.2,
    "use_mmap": True,
}


# ==============================================================================
# SECTION 3: GITHUB AUTHENTICATION & IN-MEMORY VECTOR STORE STATE
# - Checks for a GITHUB_TOKEN environment variable first; if absent, prompts
#   once in the terminal (allowing Enter to skip for public repositories).
# - Global variables `chunks` (text slices) and `doc_vecs` (2D NumPy embedding
#   matrix) persist in RAM across chat turns until the next repo sync.
# ==============================================================================
SERVER_GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
if not SERVER_GITHUB_TOKEN:
    SERVER_GITHUB_TOKEN = getpass.getpass(
        "Enter GitHub Token (press Enter to skip for public repos): "
    ).strip()

chunks = []
doc_vecs = None


# ==============================================================================
# SECTION 4: PYDANTIC REQUEST SCHEMAS & AUTH HEADER HELPER
# - SyncRequest validates incoming POST /sync payloads (repo slug, branch, token).
# - ChatRequest validates incoming POST /chat payloads (prompt, model, history).
# - build_auth_headers() prioritizes an optional UI token override before
#   falling back to the server-level token.
# ==============================================================================
class SyncRequest(BaseModel):
    repo: str = REPO
    branch: str = BRANCH
    token: str = ""

class ChatRequest(BaseModel):
    message: str
    model: str = "qwen3.5:9b"
    history: list = []

def build_auth_headers(ui_token: str = "") -> dict:
    token = ui_token.strip() or SERVER_GITHUB_TOKEN
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


# ==============================================================================
# SECTION 5: SINGLE-PAGE FRONTEND UI (HTML + CSS + VANILLA JS)
# - Self-contained dark-mode interface served at GET / with zero build steps.
# - Provides controls to pick a local Ollama LLM, enter repo/branch/token,
#   trigger POST /sync, and send queries to POST /chat while displaying
#   retrieved source files and similarity scores below each answer.
# ==============================================================================
HTML_PAGE = '''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Ajit GPT RAG &bull; My-AI-Journey</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", sans-serif;
      background: #060818; color: #f8fafc; min-height: 100vh;
      display: flex; justify-content: center; align-items: center; padding: 18px;
    }
    .shell-wrap {
      width: 100%; max-width: 1040px; height: 92vh; padding: 2.5px; border-radius: 26px;
      background: linear-gradient(135deg, #38bdf8, #a855f7, #ec4899, #f59e0b, #10b981);
    }
    .shell {
      width: 100%; height: 100%; border-radius: 24px; background: rgba(10, 15, 34, 0.92);
      display: flex; flex-direction: column; overflow: hidden;
    }
    .header {
      background: linear-gradient(90deg, #4f46e5, #db2777, #0891b2);
      padding: 16px 24px; display: flex; justify-content: space-between; align-items: center;
    }
    .controls { display: flex; gap: 10px; align-items: center; }
    select, .clear-btn {
      background: rgba(10, 15, 34, 0.75); color: #fff; border: 1px solid rgba(255,255,255,0.35);
      padding: 7px 13px; border-radius: 999px; font-size: 12.5px; cursor: pointer;
    }
    .repo-bar {
      padding: 12px 22px; background: rgba(15, 23, 42, 0.85); display: flex; gap: 10px; align-items: center;
    }
    .repo-bar input {
      background: #1e293b; border: 1px solid #38bdf8; border-radius: 10px; padding: 8px 12px; color: #fff;
    }
    #repoInput { flex: 1; }
    #branchInput { width: 85px; text-align: center; }
    #tokenInput { width: 180px; }
    .sync-btn {
      background: linear-gradient(135deg, #10b981, #06b6d4); border: none; border-radius: 10px;
      padding: 9px 18px; color: #fff; font-weight: 700; cursor: pointer;
    }
    #repoStatus { font-size: 12px; color: #38bdf8; font-weight: 700; }
    #chat { flex: 1; padding: 22px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; }
    .msg { max-width: 82%; padding: 14px 18px; border-radius: 18px; line-height: 1.55; white-space: pre-wrap; }
    .user { align-self: flex-end; background: linear-gradient(135deg, #7c3aed, #db2777, #f97316); }
    .bot { align-self: flex-start; background: #1e293b; border: 1px solid rgba(56, 189, 248, 0.4); }
    .bot-tag { font-size: 11px; font-weight: 800; color: #38bdf8; margin-bottom: 5px; text-transform: uppercase; }
    .sources { margin-top: 8px; padding-top: 6px; border-top: 1px solid rgba(56,189,248,0.25); font-size: 11.5px; color: #67e8f9; }
    .bar { padding: 16px 22px; background: #060a1a; display: flex; gap: 12px; }
    .bar input { flex: 1; background: #1e293b; border: 1px solid #a855f7; border-radius: 12px; padding: 12px 16px; color: #fff; }
    .send-btn {
      background: linear-gradient(135deg, #06b6d4, #8b5cf6, #ec4899); border: none; border-radius: 12px;
      padding: 0 24px; color: #fff; font-weight: 800; cursor: pointer;
    }
  </style>
</head>
<body>
  <div class="shell-wrap"><div class="shell">
    <div class="header">
      <div><h2>Ajit GPT &bull; GitHub RAG</h2><small>ajitnoogler/My-AI-Journey</small></div>
      <div class="controls">
        <select id="model">
          <option value="qwen3.5:9b">qwen3.5:9b (Coding)</option>
          <option value="qwen2.5:3b">qwen2.5:3b (Fast)</option>
          <option value="gemma4:12b">gemma4:12b (Deep)</option>
        </select>
        <button class="clear-btn" onclick="clearChat()">Clear</button>
      </div>
    </div>
    <div class="repo-bar">
      <input id="repoInput" value="ajitnoogler/My-AI-Journey" />
      <input id="branchInput" value="main" />
      <input id="tokenInput" type="password" placeholder="Optional override token..." />
      <button class="sync-btn" onclick="syncRepo()">Sync Repo</button>
      <span id="repoStatus">Ready</span>
    </div>
    <div id="chat">
      <div class="msg bot"><div class="bot-tag">Ajit GPT RAG</div>Click <b>Sync Repo</b> to index ajitnoogler/My-AI-Journey!</div>
    </div>
    <form class="bar" id="form">
      <input id="input" placeholder="Ask about your GitHub docs..." required />
      <button class="send-btn" type="submit">Ask RAG</button>
    </form>
  </div></div>
  <script>
    let history = [];
    const chat = document.getElementById("chat"), form = document.getElementById("form");
    const input = document.getElementById("input"), modelSel = document.getElementById("model");
    function clearChat() { history = []; chat.innerHTML = ""; }
    function addMsg(text, cls, sources = []) {
      const d = document.createElement("div"); d.className = "msg " + cls;
      const safe = text.replace(/</g, "&lt;").replace(/>/g, "&gt;");
      let html = cls === "bot" ? '<div class="bot-tag">Ajit GPT RAG (' + modelSel.value + ')</div>' + safe : safe;
      if (sources.length) html += '<div class="sources">Sources: ' + sources.join(" | ") + '</div>';
      d.innerHTML = html; chat.appendChild(d); chat.scrollTop = chat.scrollHeight; return d;
    }
    async function syncRepo() {
      const repo = document.getElementById("repoInput").value.trim();
      const branch = document.getElementById("branchInput").value.trim() || "main";
      const token = document.getElementById("tokenInput").value.trim();
      document.getElementById("repoStatus").textContent = "Syncing...";
      const res = await fetch("/sync", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repo, branch, token })
      });
      const data = await res.json();
      document.getElementById("repoStatus").textContent = data.status;
      addMsg(data.status, "bot");
    }
    form.onsubmit = async (e) => {
      e.preventDefault(); const text = input.value.trim(); if (!text) return;
      addMsg(text, "user"); input.value = "";
      const botDiv = addMsg("Searching & generating...", "bot");
      const res = await fetch("/chat", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, model: modelSel.value, history })
      });
      const data = await res.json();
      history.push({ role: "user", content: text }, { role: "assistant", content: data.reply });
      let html = '<div class="bot-tag">Ajit GPT RAG (' + modelSel.value + ')</div>' + data.reply.replace(/</g, "&lt;");
      if (data.sources && data.sources.length) html += '<div class="sources">Sources: ' + data.sources.join(" | ") + '</div>';
      botDiv.innerHTML = html; chat.scrollTop = chat.scrollHeight;
    };
  </script>
</body>
</html>'''


# ==============================================================================
# SECTION 6: DOCUMENT DOWNLOAD & TEXT EXTRACTION HELPER
# - Downloads each raw file from GitHub.
# - For .pdf files, wraps the binary bytes in io.BytesIO and extracts text
#   page-by-page using pypdf; for .md, .txt, and .py files, returns UTF-8 text.
# ==============================================================================
def extract_file_text(raw_url: str, path: str, headers: dict) -> str:
    resp = requests.get(raw_url, headers=headers, timeout=20)
    if resp.status_code != 200:
        return ""
    if path.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(resp.content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return resp.text


# ==============================================================================
# SECTION 7: ROOT ROUTE & GITHUB INGESTION / EMBEDDING ENDPOINT (/sync)
# - GET / serves the HTML web studio.
# - POST /sync performs the full RAG indexing pipeline:
#   1. Queries GitHub's recursive Git Trees API to list all repository blobs.
#   2. Filters for .md, .txt, .py, and .pdf files and extracts their text.
#   3. Splits text into 850-character overlapping chunks (step=700, overlap=150)
#      prefixed with `[file_path]` for source attribution.
#   4. Batch-embeds all chunks locally via Ollama (`nomic-embed-text:latest`)
#      into a NumPy matrix `doc_vecs`.
# ==============================================================================
@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE

@app.post("/sync")
def sync_github(req: SyncRequest):
    global chunks, doc_vecs
    repo_slug = req.repo.strip().strip("/")
    headers = build_auth_headers(req.token)
    tree_url = f"https://github.com{repo_slug}/git/trees/{req.branch}?recursive=1"
    r = requests.get(tree_url, headers=headers, timeout=15).json()
    if "tree" not in r:
        return {"status": f"Error: {r.get('message', 'Could not read repository')}"}
    new_chunks, file_count = [], 0
    for f in r["tree"]:
        path = f.get("path", "")
        if f.get("type") == "blob" and path.endswith((".md", ".txt", ".py", ".pdf")):
            encoded_path = quote(path, safe="/")
            raw_url = f"https://githubusercontent.com{repo_slug}/{req.branch}/{encoded_path}"
            text = extract_file_text(raw_url, path, headers)
            if not text.strip():
                continue
            file_count += 1
            for i in range(0, len(text), 700):
                piece = text[i:i+850].strip()
                if piece:
                    new_chunks.append(f"[{path}]\n{piece}")
    if not new_chunks:
        return {"status": "No readable .md, .txt, .py, or .pdf files found."}
    chunks = new_chunks
    doc_vecs = np.array(ollama.embed(model=EMBED_MODEL, input=chunks)["embeddings"])
    auth_mode = "Auth" if "Authorization" in headers else "Public"
    return {"status": f"[{auth_mode}] {len(chunks)} chunks / {file_count} files"}


# ==============================================================================
# SECTION 8: VECTOR RETRIEVAL & GROUNDED GENERATION ENDPOINT (/chat)
# - Embeds the user's question with the same `nomic-embed-text:latest` model.
# - Computes cosine similarity across all stored document vectors in one NumPy
#   matrix operation and selects the Top-4 highest-scoring chunks.
# - Injects those 4 chunks into the system prompt, appends the last 10 turns
#   of chat history, generates a grounded answer on the M3 Pro GPU, and
#   returns both the reply and deduplicated source citations with scores.
# ==============================================================================
@app.post("/chat")
def chat_endpoint(req: ChatRequest):
    if doc_vecs is None or len(chunks) == 0:
        return {"reply": "Click 'Sync Repo' first!", "sources": []}
    q_vec = np.array(ollama.embed(model=EMBED_MODEL, input=req.message)["embeddings"][0])
    scores = (doc_vecs @ q_vec) / (np.linalg.norm(doc_vecs, axis=1) * np.linalg.norm(q_vec))
    top_idx = np.argsort(scores)[::-1][:4]
    context_parts, sources = [], []
    for i in top_idx:
        file_label = chunks[i].split("]\n", 1)[0].lstrip("[")
        sources.append(f"{file_label} ({scores[i]:.2f})")
        context_parts.append(chunks[i])
    msgs = [{
        "role": "system",
        "content": f"You are Ajit GPT, a Forward Deployed AI Engineer assistant. Answer using this context from {REPO}:\n\n" + "\n\n---\n\n".join(context_parts)
    }]
    msgs.extend(req.history[-10:])
    msgs.append({"role": "user", "content": req.message})
    res = ollama.chat(model=req.model, messages=msgs, options=MAC_GPU_OPTIONS, keep_alive="15m")
    return {"reply": res["message"]["content"], "sources": list(dict.fromkeys(sources))}
