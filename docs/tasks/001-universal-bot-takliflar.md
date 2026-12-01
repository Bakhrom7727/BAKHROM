# Task 001 — Universal kanal yurituvchi botga o'tish takliflari

Sana: 2026-12-01 · Holat: **takliflar yozildi, egasi bilan kelishish kutilmoqda** · Eslatma: avvalgi bot kodi yo'q, noldan yozildi (task 002)

## Talab (egasidan)
Boshqa kanallarni kuzatib, rasm/video bilan postni olib, har bir yo'nalish (Uy-joy, AvtoSavdo, Dacha, Yangiliklar) uchun admin belgilagan shablon bo'yicha (o'z caption, telefon) o'z kanallarimizga avtomatik joylash. Botni universal kanal yurituvchi botga aylantirish bo'yicha takliflar.

---

## A. Kontentni qayta ishlash (eng katta foyda)

1. **To'liq shablon tizimi (yo'nalish bo'yicha).** Hozir faqat telefon+footer almashadi. O'rniga har yo'nalish uchun shablon matni, o'zgaruvchilar bilan:
   ```
   🏠 {turi} | {xonalar} xona | {maydon} m²
   📍 {manzil}
   💰 {narx}
   {tavsif}

   📞 {telefon}
   👉 {footer}
   #{hashtaglar}
   ```
   Admin paneldan `📝 Shablon` tugmasi + "Namuna ko'rish" (preview). Shablonda maydon topilmasa — o'sha qator avtomatik tushib qoladi.
2. **Tozalash qoidalari (per-direction):** manba telefonlari, `@username`, `t.me/...` linklar, boshqa kanal nomlari, "Obuna bo'ling", emoji-spam, ortiqcha hashtaglarni o'chirish. Qoidalar regex ro'yxati sifatida admin panelda boshqariladi.
3. **AI bilan qayta yozish (ixtiyoriy).** LLM orqali: e'lonni toza, bir xil uslubda qayta yozish, narx/xona/manzil/model/yil kabi maydonlarni JSON ko'rinishda ajratish, imlo xatolarini tuzatish, lotin↔kirill bir xillashtirish. Bu shablonni to'ldirishni ishonchli qiladi. Narx: bir post uchun juda arzon (kichik model yetarli).
4. **Albomlarni to'g'ri ishlash.** `grouped_id` bo'yicha bitta albomni yig'ib (1–2 s kutish), bitta `send_media_group` qilib yuborish; caption birinchi mediaga.
5. **Watermark / logo.** Rasmlarga o'z logotipimizni qo'yish (Pillow), videoga — ffmpeg. Manba watermarkini to'liq olib tashlash qiyin; burchakni kesish (crop) varianti mumkin.

## B. Sifat va filtrlar

6. **Dublikatni aniqlash.** Bir e'lon ko'p kanalda chiqadi. Rasm perceptual hash (pHash) + normallashtirilgan matn hash + telefon raqam bo'yicha; 3–7 kunlik oyna. Bu kanalni takror postdan saqlaydi.
7. **Filtrlar (per-direction):** majburiy/taqiqlangan kalit so'zlar, minimal media soni (masalan uy-joyda rasmsiz e'lon o'tmasin), narx oralig'i, til, reklama/kazino/kanal reklamasi bloklash, faqat ma'lum hudud (Farg'ona) bo'lsa.
8. **Avto-yo'naltirish (classifier).** Bitta manba kanal turli mavzularni yozsa, AI yoki kalit so'z bo'yicha postni to'g'ri yo'nalishga (ijara vs sotuv, uy vs dacha) yuborish.

## C. Nashr boshqaruvi

9. **Navbat va jadval.** "Darhol" o'rniga: navbat, postlar oralig'i (masalan har 10–15 daqiqada 1 ta), tungi tanaffus (00:00–07:00), kunlik limit. Telegram flood-limitlaridan ham himoya qiladi.
10. **Moderatsiya rejimi.** Har yo'nalish uchun: `Avto` / `Tasdiqlash bilan`. Tasdiqlash rejimida post admin chatiga preview bilan keladi: ✅ Joylash · ✏️ Tahrirlash · ❌ Rad etish · 🔁 Boshqa yo'nalishga.
11. **Bir manba → ko'p target, ko'p manba → bir target.** Yo'nalish = qoida (rule): manbalar to'plami + filtrlar + shablon + targetlar. Masalan bitta e'lon ham "Uy-joy", ham "Farg'ona umumiy" kanaliga.
12. **Qo'lda post yaratish.** Admin botga rasm+matn yuboradi → shablon qo'llanib kanalga chiqadi (reklama postlari uchun ham).
13. **Qayta ishlash rejimi:** manbadagi tahrir (edit) va o'chirishni kuzatib, bizning postni ham yangilash/o'chirish ("sotildi" holatlari).

## D. Statistika va monitoring

14. **Statistika:** kunlik/haftalik yuborilgan, filtrlangan, dublikat, rad etilgan; eng foydali manba kanallar; bizning postlar ko'rishlari (views).
15. **Sog'lik nazorati:** manba kanal N soatdan beri jim bo'lsa yoki userbot uzilsa — adminga ogohlantirish; xatolar logi admin chatga.
16. **Manba reytingi:** qaysi manbadan kelgan postlar ko'p filtrlanmoqda / dublikat — keraksizini o'chirishni tavsiya qilish.

## E. Universal / ko'p mijozli platforma

17. **Yo'nalishlar dinamik.** Hozir 4 ta qattiq yo'nalish. Ularni DB'dagi yozuvga aylantirish: admin paneldan `➕ Yangi yo'nalish` (nom, emoji, shablon, targetlar). Shunda bot istalgan mavzu uchun ishlaydi (ish e'lonlari, telefon savdo, yangiliklar...).
18. **Rollar:** super-admin, yo'nalish admini (faqat o'z yo'nalishini boshqaradi), moderator (faqat tasdiqlaydi).
19. **Multi-tenant (SaaS):** boshqa kanal egalari o'z userbot akkaunti/kanallari bilan ulanadi; har tenant alohida sozlamalar va limitlar; obuna to'lovi (Click/Payme). Bu botni sotiladigan mahsulotga aylantiradi.
20. **Web admin panel (keyingi bosqich):** Telegram ichidagi panel qoladi, qo'shimcha web panelda shablon muharriri, statistika grafiklari, loglar.
21. **Bir nechta userbot akkaunt.** Kanal ko'p bo'lsa yuklamani bo'lish va akkaunt ban bo'lsa zaxira.

## F. Texnik asos (tavsiya)

- **Stack:** Python 3.12, Telethon (listener), aiogram 3 (admin bot + publisher), PostgreSQL (SQLAlchemy + Alembic), Redis (navbat, albom buferi, dedupe kesh), arq/Celery yoki oddiy asyncio worker, Docker Compose.
- **Asosiy jadvallar:** `tenants`, `directions`, `sources`, `targets`, `direction_sources`, `templates`, `filters`, `cleanup_rules`, `posts` (manba msg, holat, hash'lar, target msg id), `queue`, `admins`, `stats_daily`.
- **Post holatlari:** `received → filtered|duplicate → pending_review → queued → published | rejected | failed`.
- **Xavfsizlik:** userbot session faylini sir sifatida saqlash, `.env`, flood-wait'ni to'g'ri kutish, userbot akkaunt bilan ko'p kanallarga birdaniga a'zo bo'lmaslik.

## G. Huquqiy/xatarlar
- Begona kanal kontentini ruxsatsiz ko'chirish shikoyat va kanal bloklanishiga olib kelishi mumkin; Telegram userbot akkauntlarini spam uchun ban qiladi. Tavsiya: postlar oralig'i, matnni qayta yozish, iloji bo'lsa manbalar bilan kelishuv.

---

## Bosqichlar (taklif)
| Bosqich | Ichiga | Natija |
|---|---|---|
| **1 (tezkor)** | #1 shablon, #2 tozalash, #4 albom, #6 dublikat, #9 navbat | Kanal sifati darhol oshadi |
| **2** | #10 moderatsiya, #7 filtrlar, #14–15 statistika/monitoring, #3 AI | Nazorat va barqarorlik |
| **3** | #17 dinamik yo'nalishlar, #18 rollar, #11, #12, #13 | Universal kanal bot |
| **4** | #19 multi-tenant, #20 web panel, #21 | Sotiladigan mahsulot |

## Bajarilgan ishlar
- 2026-12-01: Skrinshotlar tahlil qilindi, `PROJECT_CONTEXT.md` va shu fayl yaratildi.

## Qolgan ishlar
- Egasidan mavjud kod repozitoriysini olish, takliflarni kodga moslash.
- Qaysi bosqichdan boshlashni kelishish.
