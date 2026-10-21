import os
import sys
import time
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()

def main():
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_key:
        print("[Error] GROQ_API_KEY is missing from .env")
        sys.exit(1)

    from groq import Groq
    client = Groq(api_key=groq_key)

    print("\n" + "=" * 60)
    print(">>> 4. GROQ LLM MODELS LIST & BENCHMARK <<<")
    print("=" * 60)

    # 1. Fetch available models
    models_data = client.models.list().data
    all_model_ids = [m.id for m in models_data]
    print(f"Total models available on your Groq account: {len(all_model_ids)}")
    print("All models on account:")
    for mid in sorted(all_model_ids):
        print(f" - {mid}")

    # 2. Select top 2-3 general chat models
    # Exclude audio, guard, and embedding models
    chat_candidates = [
        m for m in all_model_ids
        if not any(x in m.lower() for x in ["whisper", "guard", "embed", "orpheus", "allam"])
    ]
    
    # Priority preferences: strong general reasoning models
    priority_order = [
        "llama-3.3-70b-versatile",
        "llama-3.1-70b-versatile",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
        "llama-3.1-8b-instant",
        "llama3-70b-8192",
        "llama3-8b-8192",
        "mixtral-8x7b-32768",
        "gemma2-9b-it"
    ]
    
    selected_models = []
    for p in priority_order:
        if p in all_model_ids and p not in selected_models:
            selected_models.append(p)
        if len(selected_models) == 3:
            break
            
    # Fallback to any remaining chat candidates if needed
    for c in chat_candidates:
        if len(selected_models) == 3:
            break
        if c not in selected_models:
            selected_models.append(c)

    print("\nSelected models to benchmark (top general chat models):")
    for sm in selected_models:
        print(f" * {sm}")

    prompt = (
        "You are an expert technical interviewer. An interviewee asks for advice on: "
        "'How to handle an ambiguous project requirement from a non-technical stakeholder.' "
        "Provide a structured, professional, and empathetic answer in about 150 words."
    )

    results = []
    for model_name in selected_models:
        print("\n" + "-" * 55)
        print(f"Testing model: {model_name}...")
        t0 = time.perf_counter()
        try:
            resp = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a concise, professional technical interviewer."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=300
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000
            reply_text = resp.choices[0].message.content.strip()
            word_count = len(reply_text.split())

            print(f"Latency:    {elapsed_ms:.1f} ms")
            print(f"Word Count: {word_count} words")
            print(f"Response:\n{reply_text}")

            results.append({
                "model": model_name,
                "latency_ms": elapsed_ms,
                "word_count": word_count,
                "reply": reply_text
            })
        except Exception as e:
            print(f"Failed for {model_name}: {e}")

    return results

if __name__ == "__main__":
    main()
