import pytest
from backend.llm.sentence_splitter import stream_sentences

def test_stream_sentences_basic():
    tokens = ["Hello! ", "Welcome ", "to your ", "interview. ", "Are you ", "ready?"]
    sentences = list(stream_sentences(tokens))
    assert sentences == [
        "Hello!",
        "Welcome to your interview.",
        "Are you ready?"
    ]

def test_stream_sentences_preserves_decimals():
    tokens = ["I have ", "3.5 ", "years of experience ", "with Python. ", "Sounds good!"]
    sentences = list(stream_sentences(tokens))
    assert sentences == [
        "I have 3.5 years of experience with Python.",
        "Sounds good!"
    ]

def test_stream_sentences_trailing_unpunctuated():
    tokens = ["Sentence one. ", "Sentence two without punctuation"]
    sentences = list(stream_sentences(tokens))
    assert sentences == [
        "Sentence one.",
        "Sentence two without punctuation"
    ]
