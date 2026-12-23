"""Offline integration tests: no paid AI calls are made."""
import io
from unittest.mock import patch
import fitz
import pytest
from fastapi.testclient import TestClient
from app.ai_service import SummaryResult, chunk_text, summarize as summarize_with_local_ai
from app.main import app
import app.main as main_module
from app.pdf_service import PdfProcessingError, clean_text, extract_pdf

@pytest.fixture
def client():
    main_module.APP_PASSWORD = 'Test-Only-Password-1405'
    with TestClient(app) as c:
        login = c.post('/api/login', data={'username': 'professor', 'password': 'Test-Only-Password-1405'})
        assert login.status_code == 200
        yield c

def sample_pdf():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_textbox(fitz.Rect(72,72,520,700), ('Machine learning is a type of artificial intelligence.\n' * 8), fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data

def test_text_extraction():
    parsed = extract_pdf(sample_pdf())
    assert parsed.pages == 1
    assert 'Machine learning' in parsed.text

def test_bad_pdf_rejected():
    with pytest.raises(PdfProcessingError):
        extract_pdf(b'not a PDF file')

def test_chunking():
    data = 'sentence one. ' * 500
    chunks = chunk_text(data, size=600, overlap=50)
    assert len(chunks) > 2
    assert all(0 < len(c) <= 600 for c in chunks)

def test_auth_required():
    with TestClient(app) as anonymous:
        assert anonymous.get('/api/history').status_code == 401

def test_home_and_status(client):
    assert client.get('/').status_code == 200
    assert 'ai_configured' in client.get('/api/status').json()

def test_invalid_upload(client):
    response = client.post('/api/summarize', data={'level':'medium','language':'fa'}, files={'file':('bad.pdf',b'hello','application/pdf')})
    assert response.status_code == 400

def test_end_to_end_mocked_ai(client):
    with patch('app.main.summarize',return_value=SummaryResult('A test summary', ['Point one'], ['AI'])):
        response = client.post('/api/summarize', data={'level':'medium','language':'fa'}, files={'file':('demo.pdf',sample_pdf(),'application/pdf')})
    assert response.status_code == 200, response.text
    result=response.json()
    assert result['summary']=='A test summary'
    doc_id=result['id']
    assert any(d['id']==doc_id for d in client.get('/api/history').json())
    assert client.get(f'/api/history/{doc_id}').json()['summary']=='A test summary'
    assert 'A test summary' in client.get(f'/api/history/{doc_id}/download').text
    assert client.delete(f'/api/history/{doc_id}').status_code==204
    assert client.get(f'/api/history/{doc_id}').status_code==404


def test_summarize_uses_local_model_mock():
    fake = '{"summary":"خلاصه آزمایشی","key_points":["نکته اول"],"keywords":["هوش مصنوعی"]}'
    with patch('app.ai_service._ask', return_value=fake) as ask:
        result = summarize_with_local_ai('این یک متن آزمایشی کافی برای خلاصه سازی است. ' * 8, 'short', 'fa')
    assert result.summary == 'خلاصه آزمایشی'
    assert result.key_points == ['نکته اول']
    assert result.keywords == ['هوش مصنوعی']
    assert ask.call_args.kwargs['json_mode'] is True

def test_empty_text_rejected_by_summarizer():
    from app.ai_service import AIServiceError
    with pytest.raises(AIServiceError):
        summarize_with_local_ai('', 'short', 'fa')

def test_user_histories_are_isolated(client):
    with patch('app.main.summarize', return_value=SummaryResult('private summary', ['secret point'], ['private'])):
        response = client.post('/api/summarize', data={'level':'medium','language':'fa'}, files={'file':('private.pdf',sample_pdf(),'application/pdf')})
    assert response.status_code == 200
    doc_id = response.json()['id']
    other = TestClient(app)
    import time
    registered = other.post('/api/register', data={'username':f'second_{time.time_ns()}','password':'Second-User-Password-1405'})
    assert registered.status_code == 200
    assert other.get('/api/history').json() == []
    assert other.get(f'/api/history/{doc_id}').status_code == 404
    assert other.delete(f'/api/history/{doc_id}').status_code == 404


def test_long_document_uses_hierarchical_reduction():
    from app.ai_service import summarize as summarize_ai
    calls = []
    final_json = '{"summary":"خلاصه نهایی","key_points":["نکته"],"keywords":["کلید"]}'

    def fake_ask(instructions, content, max_output_tokens=1700, json_mode=False):
        calls.append((content, max_output_tokens, json_mode))
        if json_mode:
            return final_json
        return "یادداشت فشرده بخش"

    with patch('app.ai_service._ask', side_effect=fake_ask):
        result = summarize_ai(('متن علمی آزمایشی ' * 7000), 'medium', 'fa')

    assert result.summary == 'خلاصه نهایی'
    # More than four initial chunks should trigger at least one reduction pass.
    assert len(calls) > 5
    assert calls[-1][2] is True
