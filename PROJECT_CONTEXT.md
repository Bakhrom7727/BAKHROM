# PROJECT_CONTEXT — Avto Posting bot

> **Har bir yangi topshiriqdan oldin shu faylni o'qing.** Bu fayl loyihaning yagona "xotirasi": maqsad, arxitektura, qarorlar, holat, rejalar. Har bir katta o'zgarishdan keyin yangilang. Alohida topshiriqlar: `docs/tasks/`.

Oxirgi yangilanish: 2026-12-01

---

## 1. Maqsad
Boshqa (begona) Telegram kanallarni kuzatib, ulardagi e'lonlarni (rasm/video bilan) olib, **o'zimizning kanallarga o'zimizning shablon bo'yicha** (o'z telefon, footer) qayta joylaydigan bot. Yo'nalishlar: 🏠 Uy-joy, 🚗 AvtoSavdo, 🏡 Dacha, 📰 Yangiliklar (+ admin paneldan istalgan yangi yo'nalish). Uzoq muddatli maqsad: **universal kanal yurituvchi bot**, keyinchalik ko'p mijozli (SaaS).

## 2. Holat
- Egasining avvalgi botining kodi **yo'q** (faqat admin panel skrinshotlari bor edi). Bot **noldan** yozildi.
- **1-bosqich (MVP) yozildi va unit/integratsiya testlari o'tadi (11 ta).** Haqiqiy Telegram akkaunt bilan hali sinalmagan (token/API kalitlari kerak).
- Kod saqlanadigan joy: egasining private GitHub repo `avto-posting-bot` (egasi ochishi kutilmoqda). Vaqtincha nusxa: loyiha fayllari `avto-posting-bot/`.

## 3. Stack
Python 3.12 · aiogram 3 (admin bot + nashr) · Telethon (userbot, manba kuzatish) · SQLAlchemy 2 async (SQLite default, `DATABASE_URL` bilan Postgres) · Pillow + ImageHash (pHash) · Docker Compose. Bitta jarayon: bot polling + userbot + publisher bitta asyncio loopda.

## 4. Arxitektura
```
Manba kanal ──(Telethon NewMessage / Album)──► userbot.py ──► pipeline.process()
   clean_text → filters.check → dedupe (matn hash) → media yuklash → dedupe (pHash) → template.render
   → Post(status=queued | pending_review)
publisher.py (har 15 s): yo'nalish bo'yicha interval / tungi tanaffus / kunlik limit → Bot API → Bizning kanal
pending_review → bot/review.py → adminlarga preview + ⚡/✅/✏️/❌
```

### Fayllar
| Fayl | Vazifa |
|---|---|
| `app/__main__.py` | Ishga tushirish, admin filtri, routerlar, tasklar |
| `app/config.py` | `.env` sozlamalari (pydantic-settings) |
| `app/models.py` | `Direction`, `Source`, `Post`, `Setting`; `PostStatus` |
| `app/db.py` | Engine/sessiya, global sozlamalar (`autopost`) |
| `app/seed.py` | Bo'sh DB da 4 ta standart yo'nalish yaratadi |
| `app/userbot.py` | Telethon handlerlar, albom, catch-up, kanalga qo'shilish (`resolve_and_join`) |
| `app/pipeline.py` | Qayta ishlash zanjiri, media fayllar (`data/media/<post_id>/`) |
| `app/publisher.py` | Navbat, `send_post` (yakka/albom/matn; >49MB userbot orqali) |
| `app/processing/cleaner.py` | Telefon (UZ formatlar, narxni tegmaydi), @username, link, hashtag, reklama qatorlari |
| `app/processing/template.py` | Shablon, HTML escape, caption 1024/4096 limitiga qisqartirish |
| `app/processing/dedupe.py` | Matn hash, pHash, hamming |
| `app/processing/filters.py` | Media majburiy, stop/majburiy so'zlar, min uzunlik |
| `app/bot/ui.py` | Panel matnlari va tugmalari |
| `app/bot/admin.py` | Panel handlerlari, FSM (`Input.waiting` + `field`) |
| `app/bot/review.py` | Moderatsiya |
| `scripts/login.py` | Userbot sessiyasini yaratish |
| `tests/` | pytest (processing + pipeline integratsiya) |

### Ma'lumotlar modeli (asosiy)
- **Direction**: name, emoji, enabled, target_chat_id/title, phone, footer, template, mode(`auto`/`review`), interval_minutes, quiet_start/end (mahalliy soat), daily_limit, require_media, min_text_len, stop_words, required_words, cleanup_patterns, last_published_at.
- **Source**: direction_id, chat_id (`-100…`), username, title, last_msg_id, last_seen_at, enabled. Bir kanal bir nechta yo'nalishga ulanishi mumkin.
- **Post**: direction_id, source_chat_id, source_msg_id (unikal), original_text, final_text (HTML), media (JSON yo'llar), text_hash, phashes, status, reason, target_msg_ids, published_at.
- **Post statuslari**: `queued`, `pending_review`, `published`, `rejected`, `filtered`, `duplicate`, `failed`.

## 5. Muhim qarorlar
| Sana | Qaror | Sabab |
|---|---|---|
| 2026-12-01 | Yo'nalishlar DB da, qattiq kodlanmagan | Universal bot: istalgan mavzu qo'shiladi |
| 2026-12-01 | Nashr Bot API orqali (kanal nomidan), >49MB fayl userbot orqali | Bot API yuklash limiti 50MB |
| 2026-12-01 | Yangi manbaning eski postlari olinmaydi; restartda oxirgi 30 tagacha catch-up | Kanalni eski postlar bilan to'ldirmaslik |
| 2026-12-01 | Shablon/footer HTML, manba matni escape qilinadi | Xavfsiz formatlash |
| 2026-12-01 | Dublikat oynasi 5 kun, pHash farqi ≤6 (`.env`) | Bir e'lon ko'p kanalda chiqadi |
| 2026-12-01 | Standart: Uy-joy/Avto/Dacha media majburiy, interval 10 daq, tanaffus 00–07 | Sifat va flood himoyasi |
| 2026-12-01 | Kod egasining private GitHub repo sida | Egasi tanladi |

## 6. Avvalgi botdan ma'lum sozlamalar (skrinshotlardan)
- Uy-joy target: `-1001246394940` (Farg'ona Uylari savdosi), footer: `Eng Arzon Uylar : https://t.me/uyjoybar`, telefon kiritilmagan.
- Uy-joy manbalari: @uyjoysavddo @fargonauyjoyxizmati @Fargonauybozor_oldisotdi @Fargona_uy_joy_savdo11 @fargona_uy_joy_ijara_Vodiy @fargona_ijarav @Fergana28 @arenda_ijara_joy @Fergana_houses @Fargona_uy_joy_bozori_ijaraga_kv
- AvtoSavdo: @MargilonavtoN1 @vodiybozor_mashinabozor @engarzon_arzoni @vodiybozor_avto_elon @avtobozor @Mashina_Bozori_Uzb
- Dacha: @arzon_dacha_dacalar_chorvoqz1 @dacha28 @Dacha_bor_uzb @dacha_chorvoqda @dachabor_uzz @dachalar_uz0
- (Ro'yxatni «➕ Kanal qo'shish» ga bitta xabar qilib yuborish mumkin.)

## 7. Ochiq vazifalar / ma'lum cheklovlar
- [ ] GitHub repo ochilishi va push.
- [ ] Haqiqiy akkauntlar bilan sinov (BOT_TOKEN, API_ID/HASH, userbot sessiya).
- [ ] FSM xotirada (MemoryStorage) — restartda yarim kiritilgan amal yo'qoladi; kerak bo'lsa Redis.
- [ ] Manbadagi edit/delete kuzatilmaydi (2-3 bosqich).
- [ ] Alembic migratsiyalari yo'q (`create_all`); sxema o'zgarsa qo'shish kerak.
- [ ] Watermark, AI qayta yozish, rollar, multi-tenant — rejada (task 001).

## 8. Topshiriqlar
| # | Fayl | Holat |
|---|---|---|
| 001 | [docs/tasks/001-universal-bot-takliflar.md](docs/tasks/001-universal-bot-takliflar.md) | Takliflar va bosqichlar |
| 002 | [docs/tasks/002-mvp-noldan.md](docs/tasks/002-mvp-noldan.md) | 1-bosqich MVP yozildi, testlar o'tadi |
