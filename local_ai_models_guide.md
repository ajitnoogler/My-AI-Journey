# Local AI Models Architecture: Hugging Face vs. Ollama

This guide documents the local AI models cached on macOS (Apple Silicon) across **Hugging Face Hub** (`~/.cache/huggingface/hub`) and **Ollama** (`ollama list`), detailing their architectures, parameter sizes, use cases, and how they work together in production RAG and agentic pipelines.

---

## 1. Cached Hugging Face Models (13 Task-Specific Models)

These lightweight, specialized models are loaded directly into Python memory via `transformers` or `sentence-transformers`. They act as modular pipeline components for embeddings, reranking, classification, audio transcription, and OCR.

| # | Model Name | Category | Primary Use Case | Approx. Size (Params) |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `sentence-transformers/all-MiniLM-L6-v2` | Text Embeddings | Converts sentences into 384-dimensional vectors for semantic search and RAG retrieval. | 22.7M |
| 2 | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Search Reranking | Scores query-document pairs to re-rank initial vector search results for higher RAG accuracy. | 22.7M |
| 3 | `gpt2` | Text Generation | Classic causal language model used for basic text completion, tokenization testing, and LLM fundamentals. | 124M |
| 4 | `distilgpt2` | Text Generation | Lightweight, faster distilled version of GPT-2 for low-latency text generation and prototyping. | 82M |
| 5 | `google/flan-t5-small` | Seq2Seq / Instruction | Instruction-tuned encoder-decoder model for translation, basic Q&A, and structured text tasks. | 80M |
| 6 | `sshleifer/distilbart-cnn-12-6` | Summarization | Condenses long articles, reports, or documents into concise summaries. | 306M |
| 7 | `distilbert-base-uncased-finetuned-sst-2-english` | Text Classification | Sentiment analysis—classifies English text as positive or negative. | 67M |
| 8 | `distilbert-base-cased-distilled-squad` | Extractive Q&A | Extracts exact answer spans from a given context paragraph (SQuAD-style reading comprehension). | 65M |
| 9 | `openai/clip-vit-base-patch32` | Multimodal (Image + Text) | Aligns images and text in the same vector space for zero-shot image classification and image search. | 151M |
| 10 | `openai/whisper-tiny` | Speech-to-Text (ASR) | Ultra-fast audio transcription and speech recognition for lightweight local testing. | 39M |
| 11 | `openai/whisper-small` | Speech-to-Text (ASR) | More accurate multilingual audio transcription while remaining fast on Apple Silicon. | 244M |
| 12 | `laion/clap-htsat-unfused` | Multimodal (Audio + Text) | Connects audio clips and text descriptions for zero-shot sound classification and audio search. | ~192M |
| 13 | `microsoft/trocr-base-printed` | Optical Character Recognition (OCR) | Extracts printed text from scanned documents, receipts, or screenshots. | 334M |

### Pipeline Groupings
* **RAG Retrieval & Extraction (Models 1, 2, 5, 8):** `all-MiniLM-L6-v2` retrieves candidate chunks, `ms-marco-MiniLM-L-6-v2` reranks them, and `flan-t5-small` or `distilbert-...-squad` extracts/generates answers.
* **Multimodal Processing (Models 9, 10, 11, 12, 13):** `CLIP` handles image-text search, `CLAP` handles audio-text search, `Whisper` transcribes speech, and `TrOCR` extracts text from images.

---

## 2. Installed Ollama Models (`ollama list`)

These models run inside Ollama's background C++ inference server (`llama.cpp`) and are accessed over a local HTTP REST API (`http://localhost:11434`).

| Model Name | ID | Disk Size | Primary Role |
| :--- | :--- | :--- | :--- |
| `gemma4:12b` | `c7597fc90b86` | 7.7 GB | Heavy-duty general reasoning, coding, and complex prompt synthesis. |
| `qwen3.5:9b` | `d63f830f28d5` | 7.6 GB | Fast coding assistant, agentic tool-calling, and local chat API backend. |
| `nomic-embed-text:latest` | `0a109f422b47` | 274 MB | Dedicated 768-dimensional text embedding model with an 8,192-token context window. |
| `qwen2.5:3b` | `357c53fb659c` | 1.9 GB | Lightweight, ultra-fast LLM for quick local testing and low-memory tasks. |

---

## 3. Architectural Differences: Hugging Face vs. Ollama

| Feature | Hugging Face Models (`~/.cache/huggingface`) | Ollama Models (`ollama list`) |
| :--- | :--- | :--- |
| **Architecture & Scale** | **Task-specific specialists** (22M to 334M parameters) built for single tasks (OCR, audio, sentiment, reranking). | **General-purpose LLMs** (3B to 12B parameters) plus a dedicated long-context embedding model. |
| **Execution Runtime** | Loaded directly into your Python script's memory via `transformers` or `sentence-transformers`. | Served by a background C++ engine (`llama.cpp`) over a local HTTP REST API (`localhost:11434`). |
| **Weight Precision** | Uncompressed full/half precision (`FP32` / `FP16` `.safetensors` or `.bin`). | **4-bit quantized (`GGUF`)**, compressing multi-gigabyte weights to run smoothly in unified memory. |
| **Modalities Covered** | Broad: Text, **Images** (`CLIP`, `TrOCR`), and **Audio** (`Whisper`, `CLAP`). | Primarily **Text & Code** (no native audio transcription or OCR cross-encoders). |
| **System Role** | **Pipeline components** (pre-processing, classifying, transcribing, extracting, reranking). | **The Reasoning Engine** (chat, code generation, tool-calling agents, and final RAG synthesis). |

---

## 4. How They Work Together in a Local RAG & Agentic Stack

Instead of choosing one ecosystem over the other, production AI systems combine both:

```text
[Raw Audio / Scanned Docs]
        │
        ▼  (Hugging Face: Whisper / TrOCR)
[Extracted Clean Text]
        │
        ▼  (Ollama: nomic-embed-text  OR  HF: all-MiniLM-L6-v2)
[Vector Database Search (FAISS / ChromaDB)]
        │
        ▼  (Hugging Face: ms-marco-MiniLM-L-6-v2 Cross-Encoder)
[Top-K Reranked Context]
        │
        ▼  (Ollama: qwen3.5:9b / gemma4:12b via HTTP API)
[Final Grounded Answer / Code Output]
```

---

## 5. Key Takeaways

1. **Specialists vs. Generalists:** Hugging Face models (22M–334M params) excel as fast, single-purpose pipeline tools (OCR, speech-to-text, sentiment, reranking), whereas Ollama models (3B–12B params) serve as heavy-duty reasoning, coding, and chat engines.
2. **Quantization Enables Local Scale:** Ollama uses **4-bit GGUF quantization** so 9B–12B parameter models (`qwen3.5:9b`, `gemma4:12b`) fit comfortably inside Apple Silicon unified memory, while Hugging Face models typically load in uncompressed `FP32`/`FP16` precision inside Python.
3. **Choosing the Right Embedding Model:** Both ecosystems offer text embeddings, but `nomic-embed-text` (Ollama, 768d, 8,192-token context) handles long document chunks much better than `all-MiniLM-L6-v2` (Hugging Face, 384d, 256-token context), which is best for short sentences and rapid in-memory prototyping.
4. **Reranking Requires Hugging Face:** Ollama does not natively support cross-encoder architectures, making Hugging Face's `cross-encoder/ms-marco-MiniLM-L-6-v2` essential for re-scoring and improving retrieval precision before passing context to an LLM.
5. **Multimodal Ingestion Starts in Python:** Because Ollama focuses primarily on text/code generation, raw media ingestion—such as transcribing audio (`Whisper`), searching images (`CLIP`), or reading scanned documents (`TrOCR`)—must happen in Hugging Face before feeding clean text to Ollama.
6. **Learning vs. Production LLMs:** Legacy/small generative models in Hugging Face (`gpt2`, `distilgpt2`, `flan-t5-small`) are great for studying tokenizers and encoder-decoder mechanics, whereas `qwen3.5:9b` and `gemma4:12b` in Ollama should be used for real-world synthesis and agentic tool use.
7. **Storage Hygiene (`blobs/`):** Never delete the `~/.cache/huggingface/hub/blobs` directory manually—it stores the actual shared model weights linked by the smaller `models--*` metadata folders.
