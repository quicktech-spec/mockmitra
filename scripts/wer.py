import sys
import re
from typing import Tuple, List, Dict, Any

def normalize_text_for_wer(text: str) -> List[str]:
    """
    Normalizes transcript text for fair Word Error Rate comparison:
    - Lowercase
    - Remove punctuation (commas, periods, exclamation marks, etc.)
    - Collapse redundant spaces
    - Returns list of tokenized words
    """
    cleaned = text.lower()
    # Remove punctuation except letters and numbers
    cleaned = re.sub(r"[^\w\s]", "", cleaned)
    tokens = [w.strip() for w in cleaned.split() if w.strip()]
    return tokens

def compute_wer(reference: str, hypothesis: str) -> Dict[str, Any]:
    """
    Computes Levenshtein distance on word tokens and calculates:
    WER = (Substitutions + Deletions + Insertions) / Total_Reference_Words
    
    Returns a dictionary with:
    - 'wer': float (0.0 to 1.0 or higher)
    - 'wer_percent': float (0.0% to 100.0%)
    - 'substitutions': int
    - 'deletions': int
    - 'insertions': int
    - 'hits': int
    - 'ref_words_count': int
    - 'hyp_words_count': int
    """
    ref_words = normalize_text_for_wer(reference)
    hyp_words = normalize_text_for_wer(hypothesis)

    n = len(ref_words)
    m = len(hyp_words)

    if n == 0:
        if m == 0:
            return {
                "wer": 0.0,
                "wer_percent": 0.0,
                "substitutions": 0,
                "deletions": 0,
                "insertions": 0,
                "hits": 0,
                "ref_words_count": 0,
                "hyp_words_count": 0
            }
        else:
            return {
                "wer": 1.0,
                "wer_percent": 100.0,
                "substitutions": 0,
                "deletions": 0,
                "insertions": m,
                "hits": 0,
                "ref_words_count": 0,
                "hyp_words_count": m
            }

    # Dynamic programming distance matrix: (n+1) x (m+1)
    d = [[0] * (m + 1) for _ in range(n + 1)]

    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if ref_words[i - 1] == hyp_words[j - 1]:
                d[i][j] = d[i - 1][j - 1]
            else:
                substitution = d[i - 1][j - 1] + 1
                deletion = d[i - 1][j] + 1
                insertion = d[i][j - 1] + 1
                d[i][j] = min(substitution, deletion, insertion)

    # Backtrack to count operations
    i, j = n, m
    substitutions = 0
    deletions = 0
    insertions = 0
    hits = 0

    while i > 0 or j > 0:
        if i > 0 and j > 0 and ref_words[i - 1] == hyp_words[j - 1]:
            hits += 1
            i -= 1
            j -= 1
        elif i > 0 and j > 0 and d[i][j] == d[i - 1][j - 1] + 1:
            substitutions += 1
            i -= 1
            j -= 1
        elif i > 0 and d[i][j] == d[i - 1][j] + 1:
            deletions += 1
            i -= 1
        elif j > 0 and d[i][j] == d[i][j - 1] + 1:
            insertions += 1
            j -= 1
        else:
            # Fallback diagonal
            if i > 0 and j > 0:
                substitutions += 1
                i -= 1
                j -= 1
            elif i > 0:
                deletions += 1
                i -= 1
            else:
                insertions += 1
                j -= 1

    total_edits = d[n][m]
    wer = total_edits / n
    wer_pct = round(wer * 100.0, 2)

    return {
        "wer": round(wer, 4),
        "wer_percent": wer_pct,
        "substitutions": substitutions,
        "deletions": deletions,
        "insertions": insertions,
        "hits": hits,
        "ref_words_count": n,
        "hyp_words_count": m
    }

def print_wer_report(reference: str, hypothesis: str) -> float:
    res = compute_wer(reference, hypothesis)
    print("=" * 60)
    print("WORD ERROR RATE (WER) EVALUATION REPORT")
    print("=" * 60)
    print(f"Reference:  \"{reference}\"")
    print(f"Hypothesis: \"{hypothesis}\"")
    print("-" * 60)
    print(f"Reference Words:  {res['ref_words_count']}")
    print(f"Hypothesis Words: {res['hyp_words_count']}")
    print(f"Hits:             {res['hits']}")
    print(f"Substitutions:    {res['substitutions']}")
    print(f"Deletions:        {res['deletions']}")
    print(f"Insertions:       {res['insertions']}")
    print(f"Word Error Rate:  {res['wer_percent']}% (WER = {res['wer']:.4f})")
    print("=" * 60)
    return res["wer"]

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python scripts/wer.py \"<reference text>\" \"<hypothesis text>\"")
        print("\nRunning self-check demonstration on 2 hand-made examples:")
        
        # Example 1: 1 substitution out of 10 words (10% WER)
        ref1 = "I use Docker to containerize our microservices and deploy via Kubernetes"
        hyp1 = "I use Docker to containerize our microservices and deploy using Kubernetes"
        r1 = print_wer_report(ref1, hyp1)

        # Example 2: 1 deletion, 1 insertion out of 8 words (25% WER)
        ref2 = "Main client side pe exponential backoff implement karunga"
        hyp2 = "Main client side pe exponential backoff with jitter karunga"
        r2 = print_wer_report(ref2, hyp2)
        sys.exit(0)

    ref = sys.argv[1]
    hyp = sys.argv[2]
    print_wer_report(ref, hyp)
