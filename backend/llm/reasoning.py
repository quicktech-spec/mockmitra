import re

def strip_reasoning(text: str) -> str:
    """
    Strips internal thinking/reasoning tags from model outputs before audio synthesis.
    Handles:
      - Closed tags: <think>...</think>
      - Unclosed tags: <think>... (opened and never closed)
      - Tags in the middle of sentences
      - Case-insensitive variants (<think>, <THINK>, etc.)
    """
    if not text:
        return ""

    # 1. Remove all closed <think>...</think> blocks
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)

    # 2. Remove any remaining unclosed <think>... blocks to the end of the string
    cleaned = re.sub(r"<think>.*$", "", cleaned, flags=re.DOTALL | re.IGNORECASE)

    # 3. Clean up leftover whitespace
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n\s*\n+", "\n\n", cleaned)
    
    return cleaned.strip()
