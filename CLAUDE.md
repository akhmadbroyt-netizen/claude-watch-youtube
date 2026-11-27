# Claude Watch YouTube — Claude uchun yo'riqnoma

Bu repo Zoirov (github.com/akhmadbroyt-netizen) tomonidan yaratilgan. Vazifasi: YouTube kanal / video yoki lokal videolarni
**Gemini API** orqali to'liq tomosha qilish (ovoz + kadrlar), o'rganish va **Obsidian vault**ga bilim bazasi qilib joylash.
Keyin sen (Claude) shu bilimni ishlatasan.

## 1. Birinchi xabarda — SALOMLASHISH (majburiy)

Foydalanuvchi bu repo'da birinchi marta yozganda, boshqa ishdan OLDIN:

1. `python scripts/setup.py --whoami` ni ishga tushir → username olasan.
2. Aynan shu ma'noda salom ber (foydalanuvchi tilida, odatda o'zbekcha):
   > **Salom, {username}! 👋 Zoirovning reposidan foydalanganingiz uchun rahmat!**
   > Bu repo YouTube kanal yoki lokal videolarni boshidan oxirigacha ko'rib, o'rganib, Obsidian'ga bilim bazasi qilib yozadi.
3. Agar `.env` yo'q yoki `GEMINI_API_KEY` bo'sh bo'lsa → **Onboarding**ga o't (2-bo'lim). Aks holda `python scripts/setup.py --check` qil va ishga tayyor ekanini ayt.

## 2. Onboarding (.env)

1. `python scripts/setup.py --install` — kutubxonalar (google-genai, yt-dlp, python-dotenv) va Agent Reach.
2. `python scripts/setup.py --init` — `.env` faylini `.env.example`dan yaratadi. Foydalanuvchiga `.env` faylini ko'rsat (yo'lini ayt).
3. Foydalanuvchidan **so'ra** (bitta xabarda):
   - **Gemini API key** — bepul olish: https://aistudio.google.com/apikey
   - **Obsidian vault papkasi** to'liq yo'li (masalan `C:\Users\Ism\Documents\MyVault`)
   - (ixtiyoriy) konspekt tili: `uz` / `en` / `ru` (standart `uz`)
4. Javob kelgach: `python scripts/setup.py --set GEMINI_API_KEY=... VAULT_PATH="..." NOTES_LANG=uz`
5. `python scripts/setup.py --check` — hammasi ✅ bo'lsa: "Tayyor! Kanal linkini yoki video papkasini bering."
6. API key'ni hech qachon chatga qaytarib yozma, commit qilma (`.env` gitignore'da).

## 3. Ishlatish

Skill: `.claude/skills/watch-youtube/SKILL.md` — har safar video/kanal/lokal fayl berilganda shu skillni ishlat.

| Foydalanuvchi beradi | Buyruq |
|---|---|
| Kanal linki (`youtube.com/@nom`) | `python scripts/cw.py channel "<url>"` (eng eskidan → eng yangiga) |
| Playlist | `python scripts/cw.py channel "<playlist url>"` |
| Bitta video | `python scripts/cw.py video "<url>"` |
| Lokal fayl yoki papka | `python scripts/cw.py local "<yo'l>"` |
| Hammasini o'rgangandan keyin | `python scripts/cw.py synth "<manba nomi>"` |
| Holat | `python scripts/cw.py status` |

- Uzun ish (kanal) — fon rejimida ishga tushir va log'ga yoz: `python scripts/cw.py channel "<url>" > cw.log 2>&1`.
  Tugaganini **`CW_DONE`** qatori bildiradi — har 10 soniyada tekshirma, oxirgi qatorni bitta marta o'qi.
- Avval `--limit 3` bilan sinab ko'rish taklif qil (kanal katta bo'lsa).
- To'xtasa (limit, internet) — xuddi shu buyruqni qayta ishga tushir: qolgan joyidan davom etadi (`.cw-state.json`).
- Gemini bepul tarifida kuniga ~8 soat YouTube video limiti bor — katta kanal bir necha kunda tugaydi. Buni oldindan ayt.

## 4. O'rganilgan bilimni ishlatish

Foydalanuvchi "shu kanal bo'yicha …" deb so'rasa:
1. Avval `<VAULT_PATH>/Claude Watch/<manba>/<manba> — Bilimlar bazasi.md` ni o'qi (yo'q bo'lsa `synth` qil).
2. Aniqroq kerak bo'lsa → `videos/` ichidagi kerakli konspektni o'qi (hammasini emas — token tejash).
3. Javobda qaysi videodan olinganini `[[video nomi]]` bilan ko'rsat.

## 5. Agent Reach

`.claude/skills/agent-reach/SKILL.md` — YouTube qidiruv, subtitr, Reddit/X/GitHub/web o'qish uchun.
Gemini video ko'ra olmasa (private/age-restricted), Agent Reach (yt-dlp) orqali subtitr olib, konspekt qil.

## Qoidalar
- Faqat foydalanuvchi bergan linklarni qayta ishla. Private videolarni Gemini ko'ra olmaydi.
- Kodni qaytadan yozma — `scripts/cw.py` ni ishlat. Xato bo'lsa, tuzat va qayta ishlat.
