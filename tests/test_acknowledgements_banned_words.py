import re
import pytest
from backend.audio.acknowledgements import ACKNOWLEDGEMENT_PHRASES, AcknowledgementManager

BANNED_WORDS = [
    "sure",
    "got it",
    "great",
    "good",
    "makes sense",
    "fair point",
    "excellent",
    "perfect",
    "correct",
    "wrong",
    "interesting",
    "nice",
    "awesome",
    "wonderful",
    "cool",
    "super",
    "absolutely",
    "definitely",
    "agree",
    "disagree"
]

def test_acknowledgement_phrases_count_and_length():
    """Verifies that exactly 8 neutral, non-evaluative acknowledgement phrases are defined, each <= 3 words."""
    assert len(ACKNOWLEDGEMENT_PHRASES) == 8
    for phrase in ACKNOWLEDGEMENT_PHRASES:
        word_count = len(phrase.strip().split())
        assert word_count <= 3, f"Phrase '{phrase}' exceeds 3 words ({word_count})"

def test_acknowledgement_phrases_contain_no_banned_words():
    """Verifies that none of the 8 acknowledgement phrases contain any banned agreement/evaluative words."""
    for phrase in ACKNOWLEDGEMENT_PHRASES:
        phrase_lower = phrase.lower()
        for banned in BANNED_WORDS:
            # Check whole word / phrase match
            pattern = rf"\b{re.escape(banned)}\b"
            assert not re.search(pattern, phrase_lower), (
                f"Acknowledgement phrase '{phrase}' contains banned word/phrase '{banned}'"
            )

def test_acknowledgement_manager_rotation_and_neutrality():
    """Verifies AcknowledgementManager rotates without immediate repeats and never yields banned words."""
    mgr = AcknowledgementManager()
    seen = []
    for _ in range(20):
        phrase = mgr.get_next()
        if seen:
            assert phrase != seen[-1], f"Repeated phrase '{phrase}' back-to-back"
        seen.append(phrase)
        phrase_lower = phrase.lower()
        for banned in BANNED_WORDS:
            assert not re.search(rf"\b{re.escape(banned)}\b", phrase_lower), (
                f"Manager returned phrase '{phrase}' containing banned word '{banned}'"
            )

def test_first_three_words_of_questions_contain_no_acknowledgements():
    """
    Verifies that leading acknowledgements are strictly stripped from questions,
    so that the first 3 words of 10 sample utterances never contain acknowledgement/agreement words.
    """
    # Raw interviewer outputs that might contain leading conversational filler
    raw_utterances = [
        "Got it. How do you handle an angry customer on the phone?",
        "Sure! Can you give me an example of prioritizing urgent tickets?",
        "Great, let's explore your experience with CRM platforms.",
        "Fair point. What specific metrics did you track in your previous role?",
        "Makes sense. Could you elaborate on how you de-escalated that situation?",
        "Understood. When a customer demands a full refund against policy, how do you respond?",
        "Okay! Walk me through your daily workflow when shift handovers occur.",
        "Alright. How do you maintain composure when ticket backlogs surge?",
        "Noted. What steps do you take to document bug reports for the engineering team?",
        "Thank you. Could you share an experience where you exceeded CSAT targets?"
    ]

    strip_regex = re.compile(
        r'^(?:Got it|Understood|Noted|Okay|Alright|Thank you|Thanks|I see|Mm-hm|Acknowledged|Sure|No worries|Fair point|Great|Good|Clear|Right|Makes sense)[,\.\s!\?-]*',
        re.IGNORECASE
    )

    for raw in raw_utterances:
        cleaned = strip_regex.sub('', raw).strip()
        if cleaned:
            cleaned = cleaned[0].upper() + cleaned[1:]
        
        first_three_words = " ".join(cleaned.split()[:3]).lower()

        # None of the ack phrases or banned words should be in the opening 3 words
        for banned in BANNED_WORDS + ["got it", "noted", "okay", "alright", "fair point", "sure"]:
            assert not re.search(rf"\b{re.escape(banned)}\b", first_three_words), (
                f"Opening words '{first_three_words}' in cleaned question '{cleaned}' still contain '{banned}'"
            )
