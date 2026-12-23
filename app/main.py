"""PDF Mind AI: UI, APIs and persistence."""
import json
import hashlib
import hmac
import time
import secrets
from collections import defaultdict, deque
from threading import Lock
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Depends
from fastapi.responses import HTMLResponse, Response, JSONResponse
from starlette.middleware.sessions import SessionMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request
from sqlalchemy import delete, select
from .ai_service import AIServiceError, AIServiceUnavailable, LANGUAGES, LEVELS, check_ollama, summarize, answer_question
from .rag import page_chunks
from .config import (MAX_UPLOAD_BYTES, MAX_UPLOAD_MB, ROOT, AI_MODEL, AI_PROVIDER, GROQ_MODEL, OLLAMA_BASE_URL,
                     APP_USERNAME, APP_PASSWORD, SESSION_SECRET, LOGIN_MAX_ATTEMPTS,
                     LOGIN_WINDOW_SECONDS, SUMMARY_MAX_REQUESTS, SUMMARY_WINDOW_SECONDS, SESSION_HTTPS_ONLY,
                     ALLOW_REGISTRATION, REGISTRATION_MAX_ATTEMPTS)
from .database import SessionLocal, init_db
from .models import ChatMessage, Document, DocumentDetail, User
from .pdf_service import PdfProcessingError, extract_pdf

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if APP_PASSWORD:
        with SessionLocal() as db:
            if not db.scalar(select(User).where(User.username == APP_USERNAME)):
                db.add(User(username=APP_USERNAME, password_hash=_hash_password(APP_PASSWORD)))
                db.commit()
    yield

app = FastAPI(title='PDF Mind AI', version='1.5.0', lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET, same_site='lax', https_only=SESSION_HTTPS_ONLY, max_age=60 * 60 * 8)
app.mount('/static', StaticFiles(directory=str(ROOT / 'static')), name='static')
templates = Jinja2Templates(directory=str(ROOT / 'templates'))

# Lightweight in-memory throttling is suitable for the short academic demo.
_rate_buckets = defaultdict(deque)
_rate_lock = Lock()

def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"

def _allow(key: str, limit: int, window: int) -> bool:
    # Single-instance demo protection; resets when the process restarts.
    now = time.monotonic()
    with _rate_lock:
        bucket = _rate_buckets[key]
        while bucket and now - bucket[0] > window:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True

def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 310000)
    return salt.hex() + '$' + digest.hex()

def _verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split('$', 1)
        digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt_hex), 310000)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False

def require_auth(request: Request):
    user_id = request.session.get('user_id')
    if not user_id:
        raise HTTPException(401, "برای استفاده از سامانه ابتدا وارد شوید.")
    return int(user_id)

def serialize(doc: Document, include_content: bool = True):
    data = {
        'id': doc.id,
        'filename': doc.filename,
        'file_size': doc.file_size,
        'page_count': doc.page_count,
        'text_length': doc.text_length,
        'level': doc.level,
        'language': doc.language,
        'created_at': doc.created_at.isoformat() + ('Z' if doc.created_at.tzinfo is None else ''),
    }
    if include_content:
        data.update({
            'summary': doc.summary,
            'key_points': json.loads(doc.key_points_json),
            'keywords': json.loads(doc.keywords_json),
        })
        with SessionLocal() as db:
            detail = db.get(DocumentDetail, doc.id)
        data.update(json.loads(detail.extra_json) if detail else {'concepts': [], 'objectives': [], 'conclusion': ''})
    return data

@app.get('/', response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request, 'index.html', {'max_mb': MAX_UPLOAD_MB})

@app.get('/api/auth')
def auth_status(request: Request):
    return {"authenticated": bool(request.session.get("user_id")), "username": request.session.get("username")}

@app.post('/api/register')
def register(request: Request, username: str = Form(...), password: str = Form(...)):
    if not ALLOW_REGISTRATION:
        raise HTTPException(403, 'ثبت‌نام کاربران غیرفعال است.')
    key = 'register:' + _client_key(request)
    if not _allow(key, REGISTRATION_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS):
        raise HTTPException(429, 'تعداد تلاش‌های ثبت‌نام بیش از حد مجاز است.')
    username = username.strip()
    if not (3 <= len(username) <= 80) or not username.replace('_','').replace('-','').isalnum():
        raise HTTPException(422, 'نام کاربری باید ۳ تا ۸۰ نویسه و شامل حروف، عدد، خط تیره یا زیرخط باشد.')
    if len(password) < 10 or len(password) > 200:
        raise HTTPException(422, 'رمز عبور باید حداقل ۱۰ نویسه داشته باشد.')
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == username)):
            raise HTTPException(409, 'این نام کاربری قبلاً ثبت شده است.')
        user = User(username=username, password_hash=_hash_password(password))
        db.add(user); db.commit(); db.refresh(user)
    request.session.clear(); request.session['user_id'] = user.id; request.session['username'] = user.username
    return {'ok': True, 'username': user.username}

@app.post('/api/login')
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    key = "login:" + _client_key(request)
    if not _allow(key, LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS):
        raise HTTPException(429, "تعداد تلاش‌های ورود بیش از حد مجاز است. ۱۵ دقیقه دیگر دوباره تلاش کنید.")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username.strip()))
        if not user or not _verify_password(password, user.password_hash):
            raise HTTPException(401, "نام کاربری یا رمز عبور اشتباه است.")
        request.session.clear(); request.session['user_id'] = user.id; request.session['username'] = user.username
    return {"ok": True, "username": user.username}

@app.post('/api/logout')
def logout(request: Request):
    request.session.clear()
    return {"ok": True}

@app.get('/api/status')
def status():
    health = check_ollama()
    return {
        'ok': True, 'ai_configured': health['model_installed'],
        'ollama_running': health['reachable'], 'model_installed': health['model_installed'],
        'provider': health.get('provider', AI_PROVIDER), 'model': health.get('model', GROQ_MODEL if AI_PROVIDER == 'groq' else AI_MODEL),
        'ollama_url': OLLAMA_BASE_URL if AI_PROVIDER == 'ollama' else None, 'max_upload_mb': MAX_UPLOAD_MB,
    }

@app.post('/api/summarize')
def summarize_document(request: Request, user_id: int = Depends(require_auth), file: UploadFile = File(...), level: str = Form('medium'), language: str = Form('fa')):
    if not _allow('summary:' + _client_key(request), SUMMARY_MAX_REQUESTS, SUMMARY_WINDOW_SECONDS):
        raise HTTPException(429, 'برای جلوگیری از فشار به مدل رایگان، سقف خلاصه‌سازی موقتاً تکمیل شده است. کمی بعد دوباره تلاش کنید.')
    if level not in LEVELS or language not in LANGUAGES:
        raise HTTPException(422, 'نوع خلاصه یا زبان نامعتبر است.')
    filename = Path((file.filename or 'document.pdf').replace('\\', '/')).name[:255]
    if not filename.lower().endswith('.pdf'):
        raise HTTPException(400, 'فقط فایل با پسوند PDF مجاز است.')
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    file.file.close()
    if not data:
        raise HTTPException(400, 'فایل انتخابی خالی است.')
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f'حجم فایل نباید از {MAX_UPLOAD_MB} مگابایت بیشتر باشد.')
    try:
        parsed = extract_pdf(data)
        generated = summarize(parsed.text, level, language)
    except PdfProcessingError as exc:
        raise HTTPException(400, str(exc)) from exc
    except AIServiceUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except AIServiceError as exc:
        raise HTTPException(502, str(exc)) from exc
    doc = Document(
        user_id=user_id, filename=filename, file_size=len(data), page_count=parsed.pages,
        text_length=parsed.text_length, level=level, language=language,
        summary=generated.summary,
        key_points_json=json.dumps(generated.key_points, ensure_ascii=False),
        keywords_json=json.dumps(generated.keywords, ensure_ascii=False),
    )
    with SessionLocal() as db:
        db.add(doc)
        db.commit()
        db.refresh(doc)
        extra = {'concepts': generated.concepts, 'objectives': generated.objectives, 'conclusion': generated.conclusion}
        db.add(DocumentDetail(document_id=doc.id, extra_json=json.dumps(extra, ensure_ascii=False),
                              chunks_json=json.dumps(page_chunks(parsed.text), ensure_ascii=False)))
        db.commit()
        db.refresh(doc)
        return serialize(doc)

@app.get('/api/history')
def list_history(user_id: int = Depends(require_auth)):
    with SessionLocal() as db:
        docs = db.scalars(select(Document).where(Document.user_id == user_id).order_by(Document.id.desc()).limit(100)).all()
        return [serialize(doc, include_content=False) for doc in docs]

@app.get('/api/history/{doc_id}')
def get_history(doc_id: int, user_id: int = Depends(require_auth)):
    with SessionLocal() as db:
        doc = db.scalar(select(Document).where(Document.id == doc_id, Document.user_id == user_id))
        if not doc:
            raise HTTPException(404, 'خلاصه موردنظر پیدا نشد.')
        return serialize(doc)

@app.delete('/api/history/{doc_id}', status_code=204)
def delete_history(doc_id: int, user_id: int = Depends(require_auth)):
    with SessionLocal() as db:
        doc = db.scalar(select(Document).where(Document.id == doc_id, Document.user_id == user_id))
        if not doc:
            raise HTTPException(404, 'رکورد موردنظر پیدا نشد.')
        db.execute(delete(ChatMessage).where(ChatMessage.document_id == doc_id))
        db.execute(delete(DocumentDetail).where(DocumentDetail.document_id == doc_id))
        db.delete(doc)
        db.commit()
    return Response(status_code=204)

@app.get('/api/history/{doc_id}/download')
def download_summary(doc_id: int, user_id: int = Depends(require_auth)):
    with SessionLocal() as db:
        doc = db.scalar(select(Document).where(Document.id == doc_id, Document.user_id == user_id))
        if not doc:
            raise HTTPException(404, 'خلاصه موردنظر پیدا نشد.')
        content = '\n'.join([
            'PDF Mind AI — Summary', f'File: {doc.filename}',
            f'Pages: {doc.page_count}', '', 'خلاصه:', doc.summary, '',
            'نکات کلیدی:', *['- ' + x for x in json.loads(doc.key_points_json)], '',
            'کلمات کلیدی:', '، '.join(json.loads(doc.keywords_json)),
        ])
        detail = db.get(DocumentDetail, doc_id)
        if detail:
            extra = json.loads(detail.extra_json)
            content += '\n'.join(['', '', 'مفاهیم مهم:', *extra['concepts'], '', 'اهداف و موضوعات:',
                                  *extra['objectives'], '', 'نتیجه‌گیری:', extra['conclusion']])
        filename = f'pdf-mind-summary-{doc_id}.txt'
        return Response(
            content=content.encode('utf-8-sig'), media_type='text/plain; charset=utf-8',
            headers={'Content-Disposition': f"attachment; filename*=UTF-8''{quote(filename)}"},
        )

def _owned_detail(db, doc_id: int, user_id: int) -> DocumentDetail:
    if not db.scalar(select(Document.id).where(Document.id == doc_id, Document.user_id == user_id)):
        raise HTTPException(404, 'سند موردنظر پیدا نشد.')
    detail = db.get(DocumentDetail, doc_id)
    if not detail:
        raise HTTPException(409, 'برای گفت‌وگو، این سند قدیمی را دوباره آپلود کنید.')
    return detail

def _messages(db, doc_id: int):
    return db.scalars(select(ChatMessage).where(ChatMessage.document_id == doc_id).order_by(ChatMessage.id)).all()

@app.get('/api/history/{doc_id}/chat')
def chat_history(doc_id: int, user_id: int = Depends(require_auth)):
    with SessionLocal() as db:
        _owned_detail(db, doc_id, user_id)
        return [{'role': m.role, 'content': m.content, 'pages': json.loads(m.pages_json)} for m in _messages(db, doc_id)]

@app.post('/api/history/{doc_id}/chat')
def chat(doc_id: int, question: str = Form(...), user_id: int = Depends(require_auth)):
    question = question.strip()
    if not question or len(question) > 1000:
        raise HTTPException(422, 'پرسش باید بین ۱ تا ۱۰۰۰ نویسه باشد.')
    if not _allow(f'chat:{user_id}', 10, 60):
        raise HTTPException(429, 'کمی صبر کنید و دوباره بپرسید.')
    with SessionLocal() as db:
        chunks = json.loads(_owned_detail(db, doc_id, user_id).chunks_json)
        history = [(m.role, m.content) for m in _messages(db, doc_id)]
    try:
        answer, pages = answer_question(chunks, question, history)
    except AIServiceUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except AIServiceError as exc:
        raise HTTPException(502, str(exc)) from exc
    with SessionLocal() as db:
        db.add(ChatMessage(document_id=doc_id, role='user', content=question))
        db.add(ChatMessage(document_id=doc_id, role='assistant', content=answer, pages_json=json.dumps(pages)))
        db.commit()
    return {'role': 'assistant', 'content': answer, 'pages': pages}

@app.get('/health')
def health():
    return {'ok': True}
