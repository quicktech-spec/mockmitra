import pytest
from backend.llm.reasoning import strip_reasoning

def test_closed_tag():
    raw = "<think>Let me analyze this question carefully.</think>Hello, I am ready for the interview."
    expected = "Hello, I am ready for the interview."
    assert strip_reasoning(raw) == expected

def test_unclosed_tag():
    # Opened but never closed
    raw = "<think>This thought was cut off mid-sentence and never closed"
    assert strip_reasoning(raw) == ""

def test_unclosed_tag_with_preceding_text():
    # Text before an unclosed thought tag
    raw = "Here is the valid answer. <think>This thought was cut off"
    expected = "Here is the valid answer."
    assert strip_reasoning(raw) == expected

def test_no_tag():
    raw = "This is a direct, clear response without any internal thought tags."
    assert strip_reasoning(raw) == raw

def test_tag_in_middle():
    raw = "First part of answer. <think>Hidden deliberation here</think> Second part of answer."
    expected = "First part of answer. Second part of answer."
    assert strip_reasoning(raw) == expected

def test_case_insensitivity():
    raw = "<THINK>Capital thought</THINK>Answer text."
    assert strip_reasoning(raw) == "Answer text."
