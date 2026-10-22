import pytest
from backend.audio.text_normalizer import (
    normalize_text_for_speech,
    normalize_currency,
    normalize_numbers,
    normalize_acronyms,
    strip_markdown,
    enforce_short_sentences
)
from backend.audio.acknowledgements import AcknowledgementManager, ACKNOWLEDGEMENT_PHRASES

def test_currency_normalization():
    assert "five hundred rupees" in normalize_currency("₹500")
    assert "fifteen lakh rupees" in normalize_currency("₹15,00,000")
    assert "fifty dollars" in normalize_currency("$50")
    assert "one thousand five hundred rupees" in normalize_currency("Rs. 1500")

def test_numbers_and_percentages_normalization():
    # Percentages
    norm_pct = normalize_numbers("We improved performance by 85%.")
    assert "eighty-five percent" in norm_pct

    # Decimals
    norm_dec = normalize_numbers("The latency was 17.4 milliseconds.")
    assert "seventeen point four" in norm_dec

    # Small integers
    norm_int = normalize_numbers("I worked across 3 key projects.")
    assert "three" in norm_int

def test_abbreviation_normalization():
    norm = normalize_acronyms("Our B2B product improved customer CRM and HR workflows.")
    assert "B to B" in norm
    assert "C R M" in norm
    assert "H R" in norm

    norm2 = normalize_acronyms("We achieved 99% SLA across our main API endpoints with CI/CD.")
    assert "S L A" in norm2
    assert "A P I" in norm2
    assert "C I C D" in norm2

def test_strip_markdown():
    raw = """
    ### Performance Report
    * **Latency**: `15ms`
    * _Throughput_: **High**
    > Note: All metrics verified.
    """
    cleaned = strip_markdown(raw)
    assert "###" not in cleaned
    assert "**" not in cleaned
    assert "`" not in cleaned
    assert "*" not in cleaned
    assert ">" not in cleaned
    assert "Latency: 15ms" in cleaned
    assert "Throughput: High" in cleaned

def test_full_pipeline_normalization():
    raw_speech = "In Q3, our **B2B** team saved ₹15,00,000 and achieved 98% SLA on our primary API."
    normalized = normalize_text_for_speech(raw_speech)
    assert "**" not in normalized
    assert "fifteen lakh rupees" in normalized
    assert "ninety-eight percent" in normalized
    assert "B to B" in normalized
    assert "S L A" in normalized
    assert "A P I" in normalized

def test_sentence_length_constraints():
    long_sentence = (
        "When an unexpected outage occurs in a high-concurrency production system, "
        "engineering and customer support teams must collaborate closely by checking logging dashboards, "
        "reproducing customer error reports, and deploying targeted hotfixes within thirty minutes."
    )
    # The sentence has 35 words
    assert len(long_sentence.split()) > 25

    shortened_chunks = enforce_short_sentences(long_sentence, max_words=20)
    assert len(shortened_chunks) >= 2
    for chunk in shortened_chunks:
        word_count = len(chunk.split())
        assert word_count <= 20, f"Chunk exceeded 20 words ({word_count}): '{chunk}'"

    # Average sentence length must be under 16 words
    avg_len = sum(len(c.split()) for c in shortened_chunks) / len(shortened_chunks)
    assert avg_len < 16.0

def test_acknowledgement_rotation_10_turns():
    """Verifies that across 10 turns, no acknowledgement is ever repeated twice in a row."""
    mgr = AcknowledgementManager()
    acks = [mgr.get_next() for _ in range(10)]

    print("\n10 Turn Acknowledgements:")
    for i, a in enumerate(acks, 1):
        print(f"Turn {i}: '{a}'")

    # Assert no two consecutive acknowledgements are identical
    for i in range(1, len(acks)):
        assert acks[i] != acks[i - 1], f"Turn {i} and Turn {i+1} both got '{acks[i]}'"

    # Assert strong variety (at least 8 distinct phrases used across 10 turns)
    assert len(set(acks)) >= 8
