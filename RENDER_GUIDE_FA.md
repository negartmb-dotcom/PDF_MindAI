# راهنمای استقرار PDF Mind AI روی Render با Groq

## تنظیم سرویس
در Render یک Web Service از مخزن GitHub بسازید و این تنظیمات را وارد کنید:

- Runtime / Language: Docker
- Branch: `main`
- Root Directory: اگر فایل‌ها مستقیماً در ریشه مخزن هستند خالی؛ اگر پروژه داخل پوشه `PDF-Mind-AI` است همان `PDF-Mind-AI`
- Dockerfile Path: `./Dockerfile.render-free` (نسبت به Root Directory)
- Plan: Free برای تست اولیه
- Health Check Path: `/`

## Environment Variables
این متغیرها را در بخش Environment وارد کنید؛ کلید API را هرگز در GitHub قرار ندهید:

- `AI_PROVIDER` = `groq`
- `GROQ_API_KEY` = کلید تازه ساخته‌شده از Groq Console
- `GROQ_MODEL` = `openai/gpt-oss-20b`
- `GROQ_TIMEOUT_SECONDS` = `180`
- `SESSION_SECRET` = یک رشته تصادفی بلند (در صورت استفاده از render.yaml به‌صورت خودکار ساخته می‌شود)
- `SESSION_HTTPS_ONLY` = `true`
- `ALLOW_REGISTRATION` = `true` برای ثبت‌نام اولیه؛ پس از ساخت حساب موردنیاز می‌توان آن را `false` کرد.
- `APP_PASSWORD` = اختیاری؛ اگر مقدار بدهید حساب اولیه با `APP_USERNAME` ساخته می‌شود.

## آزمایش پس از Deploy
1. ابتدا نشانی `https://YOUR-SERVICE.onrender.com/api/status` را باز کنید.
2. باید `provider` برابر `groq`، `model` برابر `openai/gpt-oss-20b` و `ai_configured` برابر `true` باشد.
3. در سایت ثبت‌نام/ورود کنید و ابتدا یک PDF متنی کوچک (۲ تا ۵ صفحه) را با زبان فارسی و سطح خلاصه متوسط آزمایش کنید.
4. اگر پاسخ 429 دریافت شد، سهمیه یا محدودیت سرعت Groq پر شده است؛ بعداً دوباره امتحان کنید.

## نکات مهم
- این نسخه از Groq API از طریق HTTPS استفاده می‌کند؛ Ollama محلی روی کامپیوتر شما برای Render لازم نیست.
- متن استخراج‌شده از PDF برای خلاصه‌سازی به Groq ارسال می‌شود؛ اسناد محرمانه یا حاوی اطلاعات شخصی را بدون مجوز بارگذاری نکنید.
- پلن رایگان Groq محدودیت نرخ و سهمیه دارد و تضمین دائمی یا نامحدود نیست. مدل و دسترسی حساب را می‌توان در فهرست رسمی مدل‌ها بررسی کرد: https://console.groq.com/docs/models
- فایل `Dockerfile.render-free` برای Render و پورت متغیر `PORT` تنظیم شده است.
- فایل `.env` واقعی را به GitHub آپلود نکنید.
- در Render Free، فایل SQLite روی دیسک موقت ممکن است با راه‌اندازی مجدد/استقرار از بین برود؛ برای ماندگاری تاریخچه، PostgreSQL متصل کنید.
