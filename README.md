# Website Loek Jorna

Portfolio van Loek Jorna: creative met een camera. Gewone HTML, CSS en JS, draait op GitHub Pages (loekjorna.nl).

## Zelf aanpassen: dubbelklik `Beheer.command`
Er opent een beheerpagina in je browser. Daar kun je:
- de grote tekst bovenaan de Werk-pagina veranderen
- je socials (YouTube, Instagram, TikTok, e-mail) aanpassen: ze staan in de footer, op Werk (‘Volg mee’) en op Over
- projecten bewerken: titel, categorie, jaar, opdrachtgever, tekst, credits en cover
- de volgorde slepen en projecten aan- of uitzetten op Werk
- **een of meer nieuwe video’s erin slepen** (te grote video’s worden automatisch lichter gemaakt): webversie, preview-loop en stills worden automatisch gemaakt
- foto's toevoegen aan een project of aan het Archief
- met **Zet online** alles naar loekjorna.nl sturen (na ongeveer een minuut live)

Alles wordt meteen opgeslagen op je Mac. Pas als je op "Zet online" drukt, gaat het live.
Stoppen: sluit het Terminal-venster.

## Pagina's
- `index.html`: Werk (showreel + mozaïek) · `werk/<id>.html`: project (automatisch gemaakt door het beheer bij opslaan, met de tekst al in de HTML voor Google; oude `project.html?id=...` links sturen hierheen door) · `archive.html`: Archief · `over.html`: Over & contact · `404.html`: pagina niet gevonden

## Techniek
- Gegevens: `data/site.json` → het beheer maakt daar automatisch `data/projects.js` van
- Beheer: `beheer/server.py` (draait alleen lokaal op je Mac, nodig: python3, ffmpeg en cwebp via Homebrew)
- `assets/video/` films · `assets/previews/` hover-loops · `assets/img/stills/` stills · `assets/img/foto/` foto's
- `beelden-inbox/`: originele bestanden (gaat niet naar GitHub)
