# MOTION.md — Loek Jorna

Lees dit voordat je iets animeert voor loekjorna.nl of Loek's video's.
Opgesteld uit de huidige site (2026-12-10). Wat hier niet staat: vraag het Loek.

## Kleuren
- #0b1a2e navy, achtergrond (ground)
- #0f2238 navy licht, vlakken en lamellen (surface)
- #f2f1ec gebroken wit, tekst en puntjes (ink)
- rgba(242,241,236,.5) gedimd wit, labels (muted)
- #d4161f rood uit het logo, alleen als accent: markeerlijn, logo-punt, vinkje (accent)

## Letters
- Newsreader (300) voor grote koppen en lopende tekst
- Space Mono (400/700), klein en in hoofdletters met ruime spatiëring, voor labels en knoppen

## Timing
- Beweging: cubic in-out, cubic-bezier(.65, 0, .35, 1). Binnenkomen: cubic-bezier(.2, .7, .2, 1)
- Een beweging duurt 0.8 tot 1.4 s. Delen starten na elkaar, met 70 tot 90 ms ertussen, nooit allemaal tegelijk
- Eén vorm die verandert, geen overvloeier van het ene beeld naar het andere

## Op de site (js/motion.js + onderaan css/style.css)
1. Logo-intro (Particle logo): één keer per bezoek, ±3.4 s, overslaan met klik of toets. De puntjes vormen het logo, dat daarna naar de header schuift
2. Hero-titel (Masked type): omlijning, vult zich van onder naar boven, met een rode markeerlijn. De subregel schuift omhoog
3. Verstuurknop: knop wordt een draaiend rondje, daarna een vinkje, en dan weer de knop. Bij een fout trilt hij en krijgt hij een rode rand

## Nooit
- Beweging bij "minder beweging" (prefers-reduced-motion): dan staat alles meteen stil
- Felle kleuren buiten dit palet, of rood als vlakvulling
- Stuiteren, confetti of speelse "party"-beweging
- De intro bij elke pagina opnieuw tonen
- Tekst of beeld laten verspringen nadat het op zijn plek staat
- Effecten op de Werk-tegels: Loek vond de lamellen lelijk en afleidend (2026-12-11). Het werk moet zelf spreken
