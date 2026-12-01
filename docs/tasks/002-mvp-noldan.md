# Task 002 — Botni noldan yaratish (1-bosqich MVP)

Sana: 2026-12-01 · Holat: **kod yozildi, testlar o'tadi; haqiqiy Telegramda sinov va GitHub push kutilmoqda**

## Talab
Egasida avvalgi bot kodi yo'q. Skrinshotlardagi funksiyalarni (yo'nalishlar, manba kanallar, bizning kanal, telefon, footer, avtomatik nashr, holat) noldan yozish + task 001 dagi 1-bosqich takliflari.

## Bajarildi
- Yo'nalishlar DB da, admin paneldan qo'shish/o'chirish/yoqish (`app/bot/admin.py`).
- Manba kanal qo'shish: @username, t.me link, yopiq taklif linki; userbot avtomatik a'zo bo'ladi; bir xabarda bir nechta link.
- Bizning kanal: @username / ID / forward; bot admin ekanligi tekshiriladi.
- Telefon, footer (HTML formatlash saqlanadi), shablon (`{text} {phone} {footer} {direction} {date}`), 👁 Namuna.
- Tozalash: UZ telefon formatlari (narxlarga tegmaydi), @username, linklar, hashtag, reklama/obuna qatorlari, bo'sh "Tel:" qatorlari, qo'shimcha regex.
- Albom (`events.Album`), video/gif, >49MB userbot orqali.
- Dublikat: matn hash + pHash, 5 kun.
- Filtrlar: media majburiy, stop/majburiy so'zlar, min matn.
- Navbat: interval, tungi tanaffus, kunlik limit, global ⚡ yoqish/o'chirish, flood (RetryAfter) kutish.
- Moderatsiya rejimi: ⚡ Hozir / ✅ Navbatga / ✏️ Tahrirlash / ❌ Rad.
- 📡 Holat (24 soat jim manbalar ⏳), 📊 Statistika (24 soat / 7 kun, status bo'yicha).
- Catch-up: restartdan keyin o'tkazib yuborilgan postlar (30 tagacha).
- Docker, README, `.env.example`, `scripts/login.py`.

## Testlar
`pytest -q` → 11 passed (cleaner, template, filters, dedupe, quiet hours, pipeline integratsiya: navbat, eski id, matn dublikati, rasm dublikati, rasmsiz filtr). Bot handlerlari faqat import/render darajasida tekshirildi — haqiqiy Telegram bilan sinalmagan.

## Qolgan ishlar
- GitHub repo ochilgach push.
- Egasi `.env` to'ldirib, `scripts/login.py`, keyin `python -m app` bilan sinash; xatolarni tuzatish.
- 2-bosqich: AI qayta yozish, edit/delete kuzatish, watermark, Redis FSM, Alembic.
