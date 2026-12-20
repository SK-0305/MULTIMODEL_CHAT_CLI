# Multi-Model Chat CLI — *Two Brains, One Conversation*

**Multi-Model Chat CLI** is a lightweight Python command-line chatbot that lets you hop between a **local LLM running via Ollama** and a **cloud-hosted LLM served via Groq**—inside the *same* shared conversation. Ask a quick question locally for free, then hand the exact same context off to a larger hosted model for a deeper answer, while tracking token usage, estimated API costs, and saving the entire session to JSON.

---

## Key Features

- **Dual-Engine Model Switching**
  - **Local:** `Qwen2.5-0.5B` (`qwen2.5:0.5b` via Ollama) — fast, offline-capable, `$0.00` token cost.
  - **Hosted:** `GPT-OSS-20B` (`openai/gpt-oss-20b` via Groq API) — larger cloud model billed at configured rates (`$0.017` / 1M input tokens, `$0.085` / 1M output tokens).
- **Shared Conversation Memory:** A unified `messages` list (seeded with a system prompt) is passed to whichever model you pick, so context carries seamlessly across switches.
- **Native Token Accounting:** Extracts real token counts directly from each provider's response metadata (`prompt_eval_count` / `eval_count` for Ollama; `usage.prompt_tokens` / `usage.completion_tokens` for Groq).
- **Cost Tracking:** Computes input/output costs against `model_rates` per million tokens.
- **Session Persistence:** Automatically exports the full session—ISO timestamp (`session_id`), per-model turn breakdown, aggregate token totals, costs, and raw transcript—to [`sample.json`](sample.json) on exit.
- **Graceful Exit:** Stops cleanly on `/exit` or `Ctrl+C` (`KeyboardInterrupt`) without losing your session log.

---

## How It Works (Architecture & Flow)

![Multi-Model Chat CLI — Execution Flow](assets/architecture-flow.svg)

1. **Bootstrap:** Loads environment variables (`load_dotenv()`), initializes the global `messages` history with the system prompt (*always ends with `'Thank you!'`*), plus counters for tokens, costs, and per-model logs.
2. **Select Model:** `change_model()` prompts you to choose `1` (local) or `2` (hosted), or type `/exit`.
3. **Send Turn:** Captures your prompt, appends it to `messages`, and routes the entire conversation history to `local_model()` or `hosted_model()`.
4. **Account & Record:** Prints the reply, updates `input_token`/`output_token`, calculates cost via `model_rates`, appends the assistant message to `messages`, and logs the turn under `models["Qwen2.5-0.5B"]` or `models["GPT-OSS-20B"]`.
5. **Loop & Switch:** Loops back to model selection for the next turn so you can switch models between messages.
6. **Persist on Exit:** Writes the complete JSON snapshot (timestamped with `datetime.datetime.now().isoformat()`) to [`sample.json`](sample.json).

---

## Requirements

- **Python 3.x**
- **Ollama** installed and running locally with the model pulled:
  ```bash
  ollama pull qwen2.5:0.5b
  ```
- **Groq API Key** stored in a `.env` file in the project root using the **exact lowercase key name** expected by [`app.py`](app.py#L43):
  ```env
  groq_api_key=your_groq_api_key_here
  ```
- **Python packages** imported in [`app.py`](app.py#L1-L8):
  ```bash
  pip install python-dotenv ollama groq requests tiktoken
  ```
  *(Note: `requests` and `tiktoken` are imported but not currently used.)*

---

## How to Run

1. **Activate your virtual environment** (optional, if using `.venv`):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
2. **Verify Ollama is serving `qwen2.5:0.5b`** locally (if you plan to use option `1`).
3. **Run the chatbot:**
   ```bash
   python app.py
   ```
4. **Interact in the terminal:**
   - Enter `1` for **Qwen2.5-0.5B** (local) or `2` for **GPT-OSS-20B** (hosted).
   - Type your message and press Enter.
   - Repeat with the same or opposite model—your history stays intact.
   - Type `/exit` (or press `Ctrl+C`) to finish and save the log to [`sample.json`](sample.json).

---

## Output Format ([`sample.json`](sample.json))

| Key | Description |
| :--- | :--- |
| `session_id` | ISO-8601 timestamp recorded when the session exits |
| `models` | Per-model list of turns (`input_tokens`, `output_tokens`, `total_tokens`, `cost`, and the turn's `messages` pair) |
| `total tokens` | Aggregate `input`, `output`, and `total` token counts across the session |
| `cost` | Aggregate `input_cost`, `output_cost`, and `total` session cost |
| `messages` | Complete chronological transcript including the system prompt |

---

## Current Caveats (Worth Knowing)

A few small details to keep in mind about the current implementation in [`app.py`](app.py):

- **No streaming yet:** Responses from both `local_model()` and `hosted_model()` are returned synchronously in a single call rather than streamed token by token.
- **Cost & per-turn token calculation:** Lines [113–121](app.py#L113-L121) and [164–173](app.py#L164-L173) multiply the *cumulative* `input_token`/`output_token` rather than the single turn's `ip_token`/`op_token`, which carries prior tokens (even from the free local model) into later cost calculations and per-turn `total_tokens`.
- **`/model` command:** The prompt mentions typing `/model` to switch, while the loop actually returns to the model picker automatically after every single turn (typing `/model` is sent as a normal prompt).
- **`change_model()` label check:** `model_no == 1` compares a string against an integer (unused downstream since `chat_model()` checks `"1"` and `"2"`).
- **Log overwrite:** [`sample.json`](sample.json) is opened in `"w"` mode, so each new session overwrites the previous file.
