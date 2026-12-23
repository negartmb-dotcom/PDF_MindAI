"""Offline tests for retrieval and grounded answering (AI is mocked)."""
from unittest.mock import patch
from app.ai_service import NOT_FOUND, answer_question, summarize
from app.rag import page_chunks, retrieve

TEXT = '[صفحه 1]\nمدیریت منابع انساني شامل جذب و آموزش است.\n[صفحه 2]\nThe marketing budget grew by 25 percent in 2025.'

def test_pages_and_persian_normalization():
    chunks = page_chunks(TEXT)
    assert [c['page'] for c in chunks] == [1, 2]
    assert retrieve(chunks, 'منابع انسانی')[0]['page'] == 1
    assert retrieve(chunks, 'marketing budget')[0]['page'] == 2
    assert retrieve(chunks, 'quantum') == []

def test_answer_returns_pages():
    with patch('app.ai_service._ask', side_effect=['marketing budget', '25 percent']):
        assert answer_question(page_chunks(TEXT), 'بودجه بازاریابی چقدر رشد کرد؟', []) == ('25 percent', [2])

def test_not_found_has_no_sources():
    with patch('app.ai_service._ask', side_effect=['', NOT_FOUND['en']]):
        assert answer_question(page_chunks(TEXT), 'Who is the author?', [])[1] == []

def test_extended_summary_fields():
    raw = '{"summary":"s","key_points":[],"keywords":[],"concepts":["c"],"objectives":["o"],"conclusion":"end"}'
    with patch('app.ai_service._ask', return_value=raw):
        result = summarize('text ' * 40, 'short', 'en')
    assert (result.concepts, result.objectives, result.conclusion) == (['c'], ['o'], 'end')
