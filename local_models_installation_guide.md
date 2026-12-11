# Step-by-Step Guide: Installing All 17 Local AI Models (Hugging Face & Ollama) on macOS that works

This guide provides reproducible instructions to set up a clean Python environment, cache all **13 Hugging Face task-specific models** (filtering out duplicate framework weights to save ~18 GB of disk space), and pull all **4 Ollama quantized models** on Apple Silicon (MacBook Pro M3).

---

## Prerequisites & Storage Requirements

* **Hardware:** Mac with Apple Silicon (M1/M2/M3/M4, 16 GB+ Unified Memory recommended)
* **Package Managers:** `conda` (Miniconda/Anaconda) and `brew` (Homebrew)
* **Estimated Disk Space:**
  * **Hugging Face Cache (PyTorch/Safetensors only):** ~6.0 GB
  * **Ollama Models (`GGUF` quantized):** ~17.5 GB
  * **Total Required Free Space:** ~25 GB

---

## Step 1: Set Up a Dedicated Conda Environment (Hugging Face)

Create an isolated Python environment and install PyTorch (with Apple Silicon MPS acceleration) along with the required Hugging Face, audio, and vision libraries.

```bash
# 1. Create and activate a clean Conda environment
conda create -n ai-env python=3.12 -y
conda activate ai-env

# 2. Install PyTorch and Hugging Face dependencies
pip install torch torchvision torchaudio
pip install transformers sentence-transformers huggingface_hub pillow soundfile librosa
```

---

## Step 2: Download All 13 Hugging Face Models

By default, `snapshot_download()` downloads every weight format in a repository (PyTorch, TensorFlow, Flax, ONNX). Use the script below with `allow_patterns` to cache only PyTorch/Safetensors weights and tokenizer/config files.

Save the following code as `download_hf_models.py`:

```python
import time
from huggingface_hub import snapshot_download

MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",
    "cross-encoder/ms-marco-MiniLM-L-6-v2",
    "gpt2",
    "distilgpt2",
    "google/flan-t5-small",
    "sshleifer/distilbart-cnn-12-6",
    "distilbert-base-uncased-finetuned-sst-2-english",
    "distilbert-base-cased-distilled-squad",
    "openai/clip-vit-base-patch32",
    "openai/whisper-tiny",
    "openai/whisper-small",
    "laion/clap-htsat-unfused",
    "microsoft/trocr-base-printed",
]

# Filter for PyTorch/Safetensors weights and essential configuration files only
PATTERNS = [
    "*.json",
    "*.safetensors",
    "*.bin",
    "*.txt",
    "*.model",
    "merges.txt",
    "vocab.*",
    "tokenizer.*",
    "preprocessor_config.json",
]

start_all = time.time()

for idx, repo_id in enumerate(MODELS, start=1):
    t0 = time.time()
    print(f"[{idx}/{len(MODELS)}] Caching {repo_id}...")
    snapshot_download(repo_id=repo_id, allow_patterns=PATTERNS)
    print(f"    Done in {time.time() - t0:.1f}s")

print("-" * 65)
print(f"All {len(MODELS)} Hugging Face models cached in {time.time() - start_all:.1f}s!")
```

Run the script in your terminal:

```bash
python download_hf_models.py
```

---

## Step 3: Install Ollama & Pull All 4 Ollama Models

1. **Install Ollama** via Homebrew (or download the macOS desktop app from [ollama.com](https://ollama.com)):

   ```bash
   brew install ollama
   ```

2. **Start the Ollama background server** (skip if the Ollama macOS menu-bar app is already running):

   ```bash
   ollama serve &
   ```

3. **Pull all 4 Ollama models** (~17.5 GB total):

   ```bash
   ollama pull gemma4:12b
   ollama pull qwen3.5:9b
   ollama pull nomic-embed-text:latest
   ollama pull qwen2.5:3b
   ```

---

## Step 4: Verify Both Installations

Run these verification commands to confirm that all 13 Hugging Face models and all 4 Ollama models are properly cached and accessible:

```bash
# 1. Inspect Hugging Face Hub cache (~/.cache/huggingface/hub)
hf cache list
# Note: Use `huggingface-cli scan-cache` if using an older huggingface_hub version

# 2. List all installed Ollama models
ollama list
```


### Expected `hf cache list` Output

```text

ID                                                      SIZE LAST_ACCESSED  LAST_MODIFIED  REFS
----------------------------------------------------- ------ -------------- -------------- ----------------
model/cross-encoder/ms-marco-MiniLM-L-6-v2             91.8M 2 hours ago    9 hours ago    main
model/distilbert-base-cased-distilled-squad           261.4M 1 hour ago     1 hour ago     main
model/distilbert-base-uncased-finetuned-sst-2-english 268.1M 2 hours ago    8 hours ago    main
model/distilgpt2                                      355.7M 2 hours ago    2 weeks ago    main
model/google/flan-t5-small                            311.1M 2 hours ago    9 hours ago    main
model/gpt2                                              2.9M 2 weeks ago    2 weeks ago    main
model/laion/clap-htsat-unfused                          1.2G 39 minutes ago 39 minutes ago main, refs/pr/3
model/microsoft/trocr-base-printed                      1.3G 24 minutes ago 24 minutes ago main
model/openai/clip-vit-base-patch32                      1.2G 1 hour ago     1 hour ago     main, refs/pr/66
model/openai/whisper-small                            971.4M 52 minutes ago 52 minutes ago main
model/openai/whisper-tiny                             155.4M 1 hour ago     1 hour ago     main
model/sentence-transformers/all-MiniLM-L6-v2          387.1M 2 hours ago    2 weeks ago    main
model/sshleifer/distilbart-cnn-12-6                     2.4G 1 hour ago     1 hour ago     main, refs/pr/29

Found 13 repo(s) for a total of 16 revision(s) and 9.0G on disk.
```

### Expected `ollama list` Output

```text
NAME                       ID              SIZE
gemma4:12b                 c7597fc90b86    7.7 GB
qwen3.5:9b                 d63f830f28d5    7.6 GB
nomic-embed-text:latest    0a109f422b47    274 MB
qwen2.5:3b                 357c53fb659c    1.9 GB
```

---

## Troubleshooting & Maintenance Notes

* **`LOAD REPORT` / `encoder.pooler` Warning on TrOCR:** When loading `microsoft/trocr-base-printed`, `transformers` logs that `encoder.pooler.dense` weights are `MISSING`. This is expected because sequence-to-sequence OCR models bypass the ViT classification pooler layer.
* **Never Delete `blobs/` Manually:** Inside `~/.cache/huggingface/hub`, the `models--*` folders contain symlinks pointing to actual weights stored in `blobs/`. Use `hf cache delete` if you ever want to reclaim disk space safely.
