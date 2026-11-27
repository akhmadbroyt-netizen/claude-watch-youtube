# 🎬 Claude Watch YouTube

**Claude + Gemini** bilan YouTube kanal, playlist, bitta video yoki kompyuteringizdagi videolarni **boshidan oxirigacha tomosha qilib** (ovoz + kadrlar), o'rganib, **Obsidian**ga bilim bazasi qilib joylaydigan repo.

> Muallif: **Zoirov** · [github.com/akhmadbroyt-netizen](https://github.com/akhmadbroyt-netizen)

## Nima qiladi
- 📺 Kanal linkini bersangiz — **eng eski videodan eng yangisigacha** hammasini ko'radi
- 📁 Lokal fayl yoki butun papkani ko'radi (Gemini File API)
- 👀 Gemini videoni haqiqatan "ko'radi": ekrandagi kod/slayd/diagramma + ovoz, ohang, montaj
- ⏱ Uzun videolarni (1 soat+) bo'laklarga bo'lib ko'radi, keyin birlashtiradi
- 🧠 Har video uchun to'liq konspekt: TL;DR, timestampli konspekt, vizual, ovoz/uslub, qo'llanma, faktlar, lug'at, action items
- 📚 `synth` — butun kanaldan **Bilimlar bazasi + Playbook** (Claude shu bilan ishlaydi)
- 🔁 To'xtasa, qolgan joyidan davom etadi; tugaganini `CW_DONE` qatori bildiradi
- 🌐 **Agent Reach** skill — YouTube qidiruv, subtitr, Reddit/X/GitHub/web

## Boshlash (eng oson yo'l)
Claude Code'ga (yoki Claude desktop) shu linkni bering:

```
https://github.com/akhmadbroyt-netizen/claude-watch-youtube — shu repo'ni clone qil va ishga tushir
```

Claude sizga salom beradi, `.env` faylini yaratadi va **Gemini API key**ni so'raydi
([bepul olish](https://aistudio.google.com/apikey)). Keyin kanal linkini bering — tamom.

## Qo'lda
```bash
git clone https://github.com/akhmadbroyt-netizen/claude-watch-youtube
cd claude-watch-youtube
python scripts/setup.py --install --init
python scripts/setup.py --set GEMINI_API_KEY=AIza... VAULT_PATH="C:\Users\Ism\Documents\MyVault"
python scripts/setup.py --check

python scripts/cw.py channel "https://www.youtube.com/@kanal" --limit 3   # sinov
python scripts/cw.py channel "https://www.youtube.com/@kanal"             # hammasi
python scripts/cw.py video   "https://www.youtube.com/watch?v=..."
python scripts/cw.py local   "D:\Videolar\Kurs"
python scripts/cw.py synth   "Kanal nomi"
python scripts/cw.py status
```

## Obsidian'da natija
```
MyVault/Claude Watch/<Kanal>/
├── <Kanal>.md                      # progress + barcha videolar ro'yxati
├── <Kanal> — Bilimlar bazasi.md    # butun kanal bilimi, playbook, uslub
└── videos/
    ├── 001 - Birinchi video.md
    └── 002 - ...
```

## Bilish kerak
- Gemini bepul tarifida kuniga ~**8 soat** YouTube video limiti bor — katta kanal bir necha kun oladi (avtomatik davom etadi).
- Faqat **public** videolar. Private/age-restricted bo'lsa — Agent Reach orqali subtitrdan konspekt.
- `.env` hech qachon commit qilinmaydi.

## Tuzilma
```
CLAUDE.md / AGENTS.md            # Claude uchun yo'riqnoma (salomlashish, onboarding, ishlatish)
.claude/skills/watch-youtube/    # asosiy skill
.claude/skills/agent-reach/      # Agent Reach skill (internet)
scripts/cw.py                    # engine
scripts/setup.py                 # .env, o'rnatish, tekshiruv
.env.example
```

MIT · Agent Reach — [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) (MIT)
