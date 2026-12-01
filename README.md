# Avto Posting bot

Boshqa Telegram kanallarni kuzatib, e'lonlarni (rasm/video/albom bilan) olib, **o'z kanallaringizga o'z shabloningiz bo'yicha** (o'z telefon, footer) joylaydigan bot. Yo'nalishlar (Uy-joy, AvtoSavdo, Dacha, Yangiliklar va istalgan yangisi) admin paneldan boshqariladi.

> Dasturchilar uchun: avval [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) ni o'qing.

## Imkoniyatlar (1-bosqich)
- Ochiq va yopiq manba kanallarni kuzatish (Telethon userbot), bot o'chiq paytdagi postlarni ham olish
- Albomlarni bitta post qilib ko'chirish (rasm, video, gif)
- Begona telefon, @username, link, hashtag, «obuna bo'ling» qatorlarini tozalash + yo'nalish bo'yicha qo'shimcha regex
- Har yo'nalish uchun shablon: `{text} {phone} {footer} {direction} {date}`, bo'sh qiymatli qator tushib qoladi
- Dublikat himoyasi: matn hash + rasm pHash (bir e'lon 5 ta kanalda chiqsa, bir marta joylanadi)
- Filtrlar: media majburiy, taqiqlangan/majburiy so'zlar, minimal matn uzunligi
- Navbat: postlar oralig'i, tungi tanaffus, kunlik limit
- Moderatsiya rejimi: post adminga keladi → ⚡ Hozir / ✅ Navbatga / ✏️ Tahrirlash / ❌ Rad
- Holat (manba kanallar, 24 soat jim qolganlar) va statistika

## O'rnatish

1. **Bot** yarating: @BotFather → token. Botni har bir **bizning** kanalga admin qiling («Xabar joylash» huquqi bilan).
2. **Userbot** uchun alohida Telegram akkaunt tayyorlang (asosiy akkaunt emas). https://my.telegram.org → API development tools → `API_ID`, `API_HASH`.
3. `.env.example` → `.env` nusxa qilib to'ldiring. `ADMIN_IDS` — botga `/id` yozib bilib olasiz.
4. Userbot sessiyasini yarating (bir marta, telefon kodi so'raladi):
   ```bash
   pip install -r requirements.txt
   python scripts/login.py
   ```
5. Ishga tushiring:
   ```bash
   python -m app
   # yoki serverda
   docker compose up -d --build
   ```
   (Docker bilan ham 4-qadamni avval lokal bajaring yoki `docker compose run --rm bot python scripts/login.py`.)

## Admin panel
Botga `/start`:
- yo'nalish → 📥 Manba kanallar (➕ bir nechta linkni bir xabarda yuborsa bo'ladi), 📤 Bizning kanal, 📞 Telefon, 📎 Footer, 📝 Shablon, 👁 Namuna, ⚙️ Nashr sozlamalari, 🚫 Filtrlar
- ⚡ Avtomatik nashr — hammasini bir tugma bilan to'xtatish/yoqish
- ➕ Yangi yo'nalish — istalgan mavzu uchun

## Testlar
```bash
pip install -r requirements-dev.txt
pytest -q
```

## Eslatmalar
- 50 MB dan katta videolarni Bot API yuklay olmaydi — ular userbot orqali yuboriladi (userbot ham bizning kanalda admin bo'lishi kerak).
- Yangi qo'shilgan manba kanalning eski postlari ko'chirilmaydi, faqat qo'shilgandan keyingilari.
- Begona kontentni ko'chirish mualliflik shikoyatlariga sabab bo'lishi mumkin; interval qo'yish va userbot akkauntini ehtiyot qilish tavsiya etiladi.
