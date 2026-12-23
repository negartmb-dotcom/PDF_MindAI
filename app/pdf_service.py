"""Validate and extract text from digitally readable PDFs."""
from dataclasses import dataclass
import re
import fitz
from .config import MAX_PAGES, MAX_TEXT_CHARS

class PdfProcessingError(Exception):
    pass

@dataclass(frozen=True)
class PdfExtraction:
    text: str
    pages: int
    text_length: int

def clean_text(text: str) -> str:
    text = text.replace('\x00', '').replace('\u200c', '\u200c')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n[ \t]*\n(?:[ \t]*\n)+', '\n\n', text)
    return text.strip()

def extract_pdf(data: bytes) -> PdfExtraction:
    if not data.startswith(b'%PDF-'):
        raise PdfProcessingError('فایل انتخاب‌شده یک PDF معتبر نیست.')
    try:
        with fitz.open(stream=data, filetype='pdf') as doc:
            if doc.needs_pass:
                raise PdfProcessingError('PDF رمزگذاری شده است. ابتدا رمز فایل را حذف کنید.')
            pages = len(doc)
            if pages == 0:
                raise PdfProcessingError('فایل PDF هیچ صفحه‌ای ندارد.')
            if pages > MAX_PAGES:
                raise PdfProcessingError(f'حداکثر تعداد صفحات مجاز {MAX_PAGES} است.')
            parts = []
            size = 0
            for i, page in enumerate(doc):
                content = clean_text(page.get_text('text', sort=True))
                if content:
                    tagged = f'\n[صفحه {i + 1}]\n{content}\n'
                    size += len(tagged)
                    if size > MAX_TEXT_CHARS:
                        raise PdfProcessingError('متن فایل بیش از حد مجاز است. PDF کوچک‌تری انتخاب کنید.')
                    parts.append(tagged)
    except PdfProcessingError:
        raise
    except (Exception,) as exc:
        raise PdfProcessingError('فایل PDF خراب یا قابل خواندن نیست.') from exc
    text = clean_text('\n'.join(parts))
    if len(text) < 80:
        raise PdfProcessingError('متن کافی در PDF پیدا نشد. فایل‌های اسکن‌شده به OCR نیاز دارند.')
    return PdfExtraction(text=text, pages=pages, text_length=len(text))
