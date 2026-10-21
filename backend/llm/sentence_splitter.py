import re
from typing import Generator, Iterable

# Common sentence boundaries, ignoring numbers (e.g. 3.5) and abbreviations
SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'‘“\u0900-\u097F])|(?<=[.!?])\n+")

def stream_sentences(token_stream: Iterable[str]) -> Generator[str, None, None]:
    """
    Consumes a stream of token strings and yields complete sentences as soon as they form.
    Handles punctuation followed by space or newline, while avoiding mid-decimal splits (e.g. 3.5).
    Yields any remaining text buffer at the end of the stream.
    """
    buffer = ""

    for token in token_stream:
        buffer += token

        # Check for sentence terminators
        # Look for [.!?] followed by whitespace or quote
        while True:
            # Match a sentence ending: . or ! or ? not immediately surrounded by digits
            match = re.search(r"([^0-9][.!?]+)(\s+)", buffer)
            if match:
                end_pos = match.end(1)
                sentence = buffer[:end_pos].strip()
                buffer = buffer[match.end():]
                if sentence:
                    yield sentence
            else:
                break

    # Yield remaining text buffer
    remaining = buffer.strip()
    if remaining:
        yield remaining
