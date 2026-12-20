import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq
from ollama import chat

SYSTEM_PROMPT = "You are a helpful assistant who always ends with 'Thank you!'."
HISTORY_DIR = Path("history")

MODELS = {
    "1": {
        "name": "Qwen2.5-0.5B",
        "model_id": "qwen2.5:0.5b",
        "provider": "ollama",
        "input_rate": 0.0,
        "output_rate": 0.0,
    },
    "2": {
        "name": "GPT-OSS-20B",
        "model_id": "openai/gpt-oss-20b",
        "provider": "groq",
        "input_rate": 0.017,
        "output_rate": 0.085,
    },
}

load_dotenv()


def call_local_model(model_id, messages):
    response = chat(model=model_id, messages=messages)
    content = (response.message.content or "").strip() if response.message else ""
    prompt_tokens = response.prompt_eval_count or 0
    completion_tokens = response.eval_count or 0
    return content, prompt_tokens, completion_tokens


def call_hosted_model(client, model_id, messages):
    response = client.chat.completions.create(model=model_id, messages=messages)
    if not response.choices:
        return "", 0, 0
    content = (response.choices[0].message.content or "").strip()
    usage = response.usage
    prompt_tokens = (usage.prompt_tokens or 0) if usage else 0
    completion_tokens = (usage.completion_tokens or 0) if usage else 0
    return content, prompt_tokens, completion_tokens


def get_groq_client():
    api_key = os.getenv("groq_api_key") or os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("Missing 'groq_api_key' (or 'GROQ_API_KEY') in environment/.env.")
    return Groq(api_key=api_key)


def select_model():
    print("\nChoose model:")
    for key, cfg in MODELS.items():
        print(f"  {key}. {cfg['name']}")
    print("Type '/exit' to quit.\n")

    while True:
        choice = input("Model : ").strip()
        if choice.lower() == "/exit":
            return None
        if choice in MODELS:
            return MODELS[choice]
        print("Invalid choice. Please enter " + " or ".join(MODELS) + " (or '/exit').")


def save_session(session_id, model_logs, total_in, total_out, cost_in, cost_out, messages):
    if not any(model_logs.values()):
        print("\nNo messages sent. Session not saved.")
        return

    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    file_path = HISTORY_DIR / f"chat_{session_id}.json"

    data = {
        "session_id": session_id,
        "models": model_logs,
        "total tokens": {
            "input": total_in,
            "output": total_out,
            "total": total_in + total_out,
        },
        "cost": {
            "input_cost": cost_in,
            "output_cost": cost_out,
            "total": cost_in + cost_out,
        },
        "messages": messages,
    }

    try:
        with file_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print(f"\nSession saved to {file_path}")
    except OSError as exc:
        print(f"\nFailed to save session: {exc}")


def chat_model():
    session_id = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    model_logs = {cfg["name"]: [] for cfg in MODELS.values()}
    total_in = total_out = 0
    cost_in = cost_out = 0.0
    groq_client = None

    try:
        while True:
            config = select_model()
            if config is None:
                break

            print(
                f"\nChat started using {config['name']}. "
                "Type '/model' to switch or '/exit' to quit.\n"
            )

            while True:
                user_input = input("You : ").strip()
                cmd = user_input.lower()

                if cmd == "/exit":
                    return save_session(
                        session_id, model_logs, total_in, total_out, cost_in, cost_out, messages
                    )
                if cmd == "/model":
                    break
                if not user_input:
                    continue

                request_messages = messages + [{"role": "user", "content": user_input}]

                try:
                    if config["provider"] == "ollama":
                        reply, in_tok, out_tok = call_local_model(
                            config["model_id"], request_messages
                        )
                    else:
                        if groq_client is None:
                            groq_client = get_groq_client()
                        reply, in_tok, out_tok = call_hosted_model(
                            groq_client, config["model_id"], request_messages
                        )
                except Exception as exc:
                    print(f"Error calling {config['name']}: {exc}\n")
                    continue

                print(f"Assistant : {reply}\n")

                turn_cost_in = (in_tok / 1_000_000) * config["input_rate"]
                turn_cost_out = (out_tok / 1_000_000) * config["output_rate"]

                total_in += in_tok
                total_out += out_tok
                cost_in += turn_cost_in
                cost_out += turn_cost_out

                turn_messages = [
                    {"role": "user", "content": user_input},
                    {"role": "assistant", "content": reply},
                ]
                messages.extend(turn_messages)

                model_logs[config["name"]].append(
                    {
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                        "total_tokens": in_tok + out_tok,
                        "cost": {
                            "input_cost": turn_cost_in,
                            "output_cost": turn_cost_out,
                        },
                        "messages": turn_messages,
                    }
                )
    except (KeyboardInterrupt, EOFError):
        print("\nChat ended.")

    save_session(session_id, model_logs, total_in, total_out, cost_in, cost_out, messages)


if __name__ == "__main__":
    chat_model()
