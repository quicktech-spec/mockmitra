import re
from typing import List

# Direct acronym pronunciations for natural phonemization
ACRONYMS = {
    "KPI": "K P I",
    "CRM": "C R M",
    "HR": "H R",
    "B2B": "B to B",
    "B2C": "B to C",
    "PR": "P R",
    "QA": "Q A",
    "SLA": "S L A",
    "API": "A P I",
    "APIs": "A P Is",
    "CI/CD": "C I C D",
    "SQL": "S Q L",
    "AI": "A I",
    "ML": "M L",
    "LLM": "L L M",
    "VAD": "V A D",
    "TTS": "T T S",
    "STT": "S T T",
    "iOS": "i O S",
    "AWS": "A W S",
    "GCP": "G C P",
    "JD": "job description",
    "JDs": "job descriptions",
    "MVP": "M V P",
    "SaaS": "SaaS",
    "ROI": "R O I",
    "DB": "database",
    "DBs": "databases",
    "OS": "O S"
}

SMALL_NUMBERS = {
    0: "zero", 1: "one", 2: "two", 3: "three", 4: "four",
    5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
    10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen",
    15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen",
    20: "twenty", 30: "thirty", 40: "forty", 50: "fifty",
    60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"
}

def int_to_words(n: int) -> str:
    """Converts an integer to English words."""
    if n < 0:
        return "negative " + int_to_words(-n)
    if n in SMALL_NUMBERS:
        return SMALL_NUMBERS[n]
    if n < 100:
        tens = (n // 10) * 10
        units = n % 10
        return f"{SMALL_NUMBERS[tens]}-{SMALL_NUMBERS[units]}"
    if n < 1000:
        hundreds = n // 100
        rem = n % 100
        res = f"{SMALL_NUMBERS[hundreds]} hundred"
        if rem:
            res += f" and {int_to_words(rem)}"
        return res
    if n < 100000:  # Up to 99,999 (Thousands)
        thousands = n // 1000
        rem = n % 1000
        res = f"{int_to_words(thousands)} thousand"
        if rem:
            res += f" {int_to_words(rem)}"
        return res
    if n < 10000000:  # Indian Lakhs (1,00,000 to 99,99,999)
        lakhs = n // 100000
        rem = n % 100000
        res = f"{int_to_words(lakhs)} lakh"
        if rem:
            res += f" {int_to_words(rem)}"
        return res
    # Indian Crores (>= 1,00,00,000)
    crores = n // 10000000
    rem = n % 10000000
    res = f"{int_to_words(crores)} crore"
    if rem:
        res += f" {int_to_words(rem)}"
    return res

def normalize_currency(text: str) -> str:
    """Normalizes Rupee (₹), Dollar ($), and Euro symbols into natural words."""
    # Indian Rupee Lakhs/Crores written like ₹15,00,000 or Rs. 1500000
    def replace_inr(m):
        raw_num = m.group(1).replace(",", "").strip()
        try:
            val = float(raw_num)
            if val.is_integer():
                return f"{int_to_words(int(val))} rupees"
            else:
                return f"{val} rupees"
        except ValueError:
            return m.group(0)

    # ₹15,00,000 or ₹500
    text = re.sub(r"[₹]\s*([\d,]+(?:\.\d+)?)", replace_inr, text)
    text = re.sub(r"(?:Rs\.?|INR)\s*([\d,]+(?:\.\d+)?)", replace_inr, text, flags=re.IGNORECASE)

    # Dollars: $50, $1.5M
    def replace_usd(m):
        raw_num = m.group(1).replace(",", "").strip()
        suffix = m.group(2) or ""
        try:
            if suffix.lower() == "m":
                return f"{raw_num} million dollars"
            if suffix.lower() == "k":
                return f"{raw_num} thousand dollars"
            val = float(raw_num)
            if val.is_integer():
                return f"{int_to_words(int(val))} dollars"
            return f"{val} dollars"
        except ValueError:
            return m.group(0)

    text = re.sub(r"\$\s*([\d,]+(?:\.\d+)?)\s*([mMkK])?", replace_usd, text)
    return text

def normalize_numbers(text: str) -> str:
    """Expands percentages, decimals, and numbers into spoken words."""
    # Percentages: 85% -> eighty-five percent
    def replace_pct(m):
        num_str = m.group(1)
        try:
            val = int(num_str)
            return f"{int_to_words(val)} percent"
        except ValueError:
            return f"{num_str} percent"

    text = re.sub(r"\b(\d+)%", replace_pct, text)

    # Decimals: 17.4 -> seventeen point four
    def replace_dec(m):
        left = int_to_words(int(m.group(1)))
        right = " ".join(SMALL_NUMBERS.get(int(d), d) for d in m.group(2))
        return f"{left} point {right}"

    text = re.sub(r"\b(\d+)\.(\d+)\b", replace_dec, text)

    # Standalone integers between 1 and 9999
    def replace_int(m):
        num = int(m.group(0))
        if 0 <= num <= 9999:
            return int_to_words(num)
        return m.group(0)

    # Replace word boundaries with numbers
    text = re.sub(r"\b\d+\b", replace_int, text)
    return text

def normalize_acronyms(text: str) -> str:
    """Expands industry acronyms so TTS voices phonemize them distinctly."""
    for acronym, expanded in ACRONYMS.items():
        pattern = r"\b" + re.escape(acronym) + r"\b"
        text = re.sub(pattern, expanded, text)
    return text

def strip_markdown(text: str) -> str:
    """Strips markdown asterisks, backticks, hashtags, quotes, and bullet symbols."""
    # Remove code blocks and inline backticks
    text = re.sub(r"```[\s\S]*?```", "", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # Remove bold and italic formatting
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"_([^_]+)_", r"\1", text)
    # Remove headers
    text = re.sub(r"^\s*#{1,6}\s+", "", text, flags=re.MULTILINE)
    # Remove markdown bullets and numbering
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)
    # Remove blockquotes
    text = re.sub(r"^\s*>\s+", "", text, flags=re.MULTILINE)
    # Normalize excessive whitespace
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()

def normalize_text_for_speech(text: str) -> str:
    """Complete text normalization pipeline for natural TTS synthesis."""
    if not text or not text.strip():
        return ""
    cleaned = strip_markdown(text)
    cleaned = normalize_currency(cleaned)
    cleaned = normalize_acronyms(cleaned)
    cleaned = normalize_numbers(cleaned)
    return cleaned

def enforce_short_sentences(text: str, max_words: int = 20) -> List[str]:
    """
    Ensures no spoken sentence exceeds max_words (under 20 words per AGENTS.md rule).
    Splits long sentences gracefully at clause boundaries (commas, semicolons, dashes).
    """
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    result = []

    for s in sentences:
        words = s.split()
        if len(words) <= max_words:
            if s.strip():
                result.append(s.strip())
        else:
            # Split by comma or semicolon
            clauses = re.split(r"([,;—–]\s*)", s)
            current_chunk = []
            for part in clauses:
                chunk_words = " ".join(current_chunk + [part]).split()
                if len(chunk_words) > max_words and current_chunk:
                    res_clause = "".join(current_chunk).strip().rstrip(",;—–")
                    if res_clause:
                        result.append(res_clause + ".")
                    current_chunk = [part]
                else:
                    current_chunk.append(part)
            if current_chunk:
                res_clause = "".join(current_chunk).strip()
                if res_clause:
                    result.append(res_clause)

    return result
