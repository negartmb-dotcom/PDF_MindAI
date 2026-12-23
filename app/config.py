"""Application configuration. Never commit actual API credentials."""
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
DB_PATH = Path(os.getenv('DATABASE_PATH', str(ROOT / 'data' / 'app.db'))).resolve()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_MB = int(os.getenv('MAX_UPLOAD_MB', '20'))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
MAX_PAGES = int(os.getenv('MAX_PAGES', '150'))
MAX_TEXT_CHARS = int(os.getenv('MAX_TEXT_CHARS', '120000'))
OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://127.0.0.1:11434').rstrip('/')
AI_MODEL = os.getenv('OLLAMA_MODEL', 'qwen2.5:3b').strip()
OLLAMA_TIMEOUT_SECONDS = int(os.getenv('OLLAMA_TIMEOUT_SECONDS', '600'))
OLLAMA_NUM_CTX = int(os.getenv('OLLAMA_NUM_CTX', '4096'))
AI_PROVIDER = os.getenv('AI_PROVIDER', 'groq').strip().lower()
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '').strip()
GROQ_MODEL = os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b').strip()
GROQ_TIMEOUT_SECONDS = int(os.getenv('GROQ_TIMEOUT_SECONDS', '180'))

# Demo authentication and abuse protection (configure these in .env before exposing a tunnel).
APP_USERNAME = os.getenv('APP_USERNAME', 'professor').strip()
APP_PASSWORD = os.getenv('APP_PASSWORD', '')
ALLOW_REGISTRATION = os.getenv('ALLOW_REGISTRATION', 'true').lower() in ('1','true','yes')
REGISTRATION_MAX_ATTEMPTS = int(os.getenv('REGISTRATION_MAX_ATTEMPTS', '3'))
SESSION_SECRET = os.getenv('SESSION_SECRET', secrets.token_urlsafe(48))
SESSION_HTTPS_ONLY = os.getenv('SESSION_HTTPS_ONLY', 'false').lower() in ('1', 'true', 'yes')
LOGIN_MAX_ATTEMPTS = int(os.getenv('LOGIN_MAX_ATTEMPTS', '5'))
LOGIN_WINDOW_SECONDS = int(os.getenv('LOGIN_WINDOW_SECONDS', '900'))
SUMMARY_MAX_REQUESTS = int(os.getenv('SUMMARY_MAX_REQUESTS', '6'))
SUMMARY_WINDOW_SECONDS = int(os.getenv('SUMMARY_WINDOW_SECONDS', '3600'))
