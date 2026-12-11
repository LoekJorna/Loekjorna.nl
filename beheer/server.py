#!/usr/bin/env python3
"""
Beheer voor loekjorna.nl — draait alleen op je eigen Mac (127.0.0.1).
Start: dubbelklik Beheer.command in de websitemap.

- Serveert de website zelf (zodat je meteen ziet wat je verandert)
- /beheer/            : de beheerpagina
- /api/site           : GET = alle gegevens, POST = opslaan (schrijft data/site.json + data/projects.js)
- /api/upload         : video of foto uploaden en automatisch omzetten
- /api/jobs/<id>      : voortgang van het omzetten
- /api/publish        : git commit + push naar GitHub (zet de site online)

Header-video (assets/video/showreel-loop.mp4) wordt automatisch opnieuw gemaakt zodra er een
project bijkomt of de volgorde/zichtbaarheid verandert: een kort fragment uit elk zichtbaar,
liggend project, in de volgorde van de Werk-pagina (nieuwste eerst), maximaal 10.
Per project kan in het beheer een eigen moment gekozen worden (veld reelStart, in seconden).
"""
import json, os, re, shutil, subprocess, threading, time, uuid, webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data' / 'site.json'
JS_OUT = ROOT / 'data' / 'projects.js'
INBOX = ROOT / 'beelden-inbox'
PORT = int(os.environ.get('BEHEER_PORT', '8765'))
os.environ['PATH'] = '/opt/homebrew/bin:/usr/local/bin:' + os.environ.get('PATH', '')

JOBS = {}
LOCK = threading.Lock()


def slugify(s):
    s = s.lower()
    for a, b in (('ë', 'e'), ('é', 'e'), ('è', 'e'), ('ï', 'i'), ('ö', 'o'), ('ü', 'u'), ('á', 'a'), ('à', 'a')):
        s = s.replace(a, b)
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s or 'project'


def load_site():
    return json.loads(DATA.read_text('utf-8'))


def save_site(site):
    with LOCK:
        DATA.write_text(json.dumps(site, ensure_ascii=False, indent=2), 'utf-8')
        JS_OUT.write_text(
            '/* AUTOMATISCH GEMAAKT door het beheer (Beheer.command). Pas niet hier aan maar in het beheer\n'
            '   of in data/site.json. */\n'
            f'window.SITE = {json.dumps(site, ensure_ascii=False, indent=2)};\n'
            'window.PROJECTS = window.SITE.projects;\n'
            'window.ARCHIVE_EXTRA = window.SITE.archiveExtra || [];\n', 'utf-8')
        write_sitemap(site)
        v = bump_data_version()
        write_project_pages(site, v)


def bump_data_version():
    """Nieuw versienummer voor data/projects.js in de pagina's, zodat browsers niet de oude projectlijst tonen."""
    v = time.strftime('%y%m%d%H%M%S')
    _bump_pages(v)
    return v


def _bump_pages(v):
    for name in ('index.html', 'archive.html', 'project.html', 'over.html', '404.html'):
        f = ROOT / name
        if f.exists():
            t = f.read_text('utf-8')
            n = re.sub(r'data/projects\.js(\?v=[^"\']*)?"', f'data/projects.js?v={v}"', t)
            if n != t:
                f.write_text(n, 'utf-8')


def write_sitemap(site):
    """sitemap.xml voor Google: vaste pagina's + elk zichtbaar project."""
    base = 'https://loekjorna.nl/'
    urls = [base, base + 'over.html', base + 'archive.html']
    urls += [f"{base}werk/{p['id']}.html" for p in site['projects'] if not p.get('hidden')]
    day = time.strftime('%Y-%m-%d')
    body = ''.join(f'  <url><loc>{u}</loc><lastmod>{day}</lastmod></url>\n' for u in urls)
    (ROOT / 'sitemap.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + body + '</urlset>\n', 'utf-8')


def _h(s):
    return (str(s if s is not None else '').replace('&', '&amp;').replace('<', '&lt;')
            .replace('>', '&gt;').replace('"', '&quot;'))


def _asset_versions():
    """Versienummers van css/js uit index.html overnemen, zodat de projectpagina's dezelfde bestanden laden."""
    t = (ROOT / 'index.html').read_text('utf-8')
    get = lambda name: (re.search(re.escape(name) + r'\?v=([^"\']+)', t) or [None, '1'])[1]
    return get('css/style.css'), get('js/site.js'), get('js/motion.js')


def write_project_pages(site, v=None):
    """Elk project krijgt een vaste pagina werk/<id>.html met de tekst al in de HTML,
    zodat Google hem kan lezen (de oude project.html?id=... stuurt hierheen door)."""
    out = ROOT / 'werk'
    out.mkdir(exist_ok=True)
    v = v or time.strftime('%y%m%d%H%M%S')
    css_v, site_v, motion_v = _asset_versions()
    all_p = site['projects']
    vis = [p for p in all_p if not p.get('hidden')]
    keep = set()
    for p in all_p:
        pid = p['id']
        L = all_p if p.get('hidden') else vis
        i = L.index(p)
        prev, nxt = L[(i - 1) % len(L)], L[(i + 1) % len(L)]
        cat = p.get('category') or 'Film'
        title = f"{p['title']} — {cat} door Loek Jorna"
        desc = (p.get('intro') or f"{p['title']}: {str(cat).lower()} van Loek Jorna ({p.get('year', '')}).")[:160]
        url = f'https://loekjorna.nl/werk/{pid}.html'
        img = 'https://loekjorna.nl/' + (p.get('cover') or 'assets/img/films/og.jpg')
        meta = [('Categorie', cat), ('Jaar', p.get('year', '')), ('Opdrachtgever', p.get('client', ''))]
        if p.get('duration'):
            meta.append(('Duur', p['duration']))
        cls = ' player--vertical' if p.get('vertical') else ''
        cls += ' player--photo' if p.get('type') == 'foto' else ''
        if p.get('type') == 'film':
            player = (f'<video src="{_h(p.get("video"))}" poster="{_h(p.get("cover"))}" playsinline preload="metadata"></video>\n'
                      f'      <button class="player__play" aria-label="Speel {_h(p["title"])} af"><span>▶</span></button>')
        else:
            player = f'<img src="{_h(p.get("cover"))}" alt="{_h(p["title"])}">'
        scls = (' stills--photo' if p.get('type') == 'foto' else '') + (' stills--vertical' if p.get('vertical') else '')
        stills = ''.join(f'<a href="{_h(s)}" class="still" data-lb="{j}"><img src="{_h(s)}" alt="Still {j + 1} uit {_h(p["title"])}" loading="lazy"></a>'
                         for j, s in enumerate(p.get('stills') or []))
        credits = ''.join(f'<div><dt>{_h(k)}</dt><dd>{_h(val)}</dd></div>' for k, val in (p.get('credits') or []))
        ld = {'@context': 'https://schema.org', '@type': 'CreativeWork', 'name': p['title'], 'url': url,
              'description': desc, 'image': img, 'genre': cat, 'inLanguage': 'nl',
              'creator': {'@type': 'Person', '@id': 'https://loekjorna.nl/#loek', 'name': 'Loek Jorna'}}
        if p.get('year'):
            ld['dateCreated'] = str(p['year'])
        if p.get('client') and p['client'] not in ('Eigen werk', 'Spec Project'):
            ld['sourceOrganization'] = {'@type': 'Organization', 'name': p['client']}
        robots = '\n  <meta name="robots" content="noindex">' if p.get('hidden') else ''
        pid_h = _h(pid)
        ld_s = json.dumps(ld, ensure_ascii=False).replace('</', '<\\/')
        meta_s = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (k, _h(val)) for k, val in meta)
        t_title, t_intro = _h(p['title']), _h(p.get('intro', ''))
        prev_id, prev_t, next_id, next_t = _h(prev['id']), _h(prev['title']), _h(nxt['id']), _h(nxt['title'])
        page = f'''<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <base href="/">
  <title>{_h(title)}</title>
  <meta name="description" content="{_h(desc)}">{robots}
  <link rel="canonical" href="{url}">
  <meta property="og:title" content="{_h(title)}">
  <meta property="og:description" content="{_h(desc)}">
  <meta property="og:image" content="{_h(img)}">
  <meta property="og:url" content="{url}">
  <meta property="og:type" content="video.other">
  <meta property="og:site_name" content="Loek Jorna">
  <meta property="og:locale" content="nl_NL">
  <meta name="twitter:card" content="summary_large_image">
  <script type="application/ld+json">{ld_s}</script>
  <link rel="icon" href="favicon.ico" sizes="any">
  <meta name="theme-color" content="#0b1a2e">
  <link rel="icon" href="assets/icons/favicon.svg?v=3" type="image/svg+xml">
  <link rel="icon" href="assets/icons/favicon-32.png?v=3" sizes="32x32" type="image/png">
  <link rel="icon" href="assets/icons/icon-192.png?v=3" sizes="192x192" type="image/png">
  <link rel="apple-touch-icon" href="assets/icons/apple-touch-icon.png?v=3">
  <link rel="preload" href="assets/fonts/newsreader-latin-opsz-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="assets/fonts/space-mono-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="css/style.css?v={css_v}">
</head>
<body data-page="project" data-id="{pid_h}">
  <!-- AUTOMATISCH GEMAAKT door het beheer uit data/site.json. Pas niet hier aan maar in het beheer. -->
  <main id="main" class="project">
    <div class="player{cls}">
      {player}
    </div>
    <section class="info">
      <div class="info__main">
        <h1 class="info__title">{t_title}</h1>
        <dl class="info__meta">{meta_s}</dl>
      </div>
      <p class="info__intro">{t_intro}</p>
    </section>
    <section class="credits">
      <h2 class="label">Credits</h2>
      <dl>{credits}</dl>
    </section>
    <section class="stills{scls}">{stills}</section>
    <nav class="pager" aria-label="Andere projecten">
      <a href="werk/{prev_id}.html" class="pager__link"><span class="label">← Vorige</span>{prev_t}</a>
      <a href="werk/{next_id}.html" class="pager__link pager__link--next"><span class="label">Volgende →</span>{next_t}</a>
    </nav>
  </main>
  <script src="data/projects.js?v={v}"></script>
  <script src="js/site.js?v={site_v}"></script>
  <script src="js/motion.js?v={motion_v}"></script>
</body>
</html>
'''
        f = out / (pid + '.html')
        keep.add(f.name)
        if not f.exists() or f.read_text('utf-8') != page:
            f.write_text(page, 'utf-8')
    for f in out.glob('*.html'):
        if f.name not in keep:
            f.unlink()


def unique_id(base, site):
    ids = {p['id'] for p in site['projects']}
    i, cand = 2, base
    while cand in ids or (ROOT / 'assets' / 'video' / f'{cand}.mp4').exists():
        cand = f'{base}-{i}'; i += 1
    return cand


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout)[-600:])
    return r.stdout


def probe(src):
    out = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(src)])
    return float(out.strip().split('\n')[0])


def to_webp(src, dst, max_w=1600, ss=None):
    """Beeld (of videoframe op tijd ss) → webp, met juiste rotatie."""
    tmp = dst.with_suffix('.tmp.png')
    cmd = ['ffmpeg', '-v', 'error', '-y']
    if ss is not None:
        cmd += ['-ss', f'{ss:.2f}']
    cmd += ['-i', str(src), '-frames:v', '1', '-vf', f"scale='min({max_w},iw)':-2", str(tmp)]
    run(cmd)
    run(['cwebp', '-quiet', '-q', '80', str(tmp), '-o', str(dst)])
    tmp.unlink(missing_ok=True)


REEL = ROOT / 'assets' / 'video' / 'showreel-loop.mp4'
REEL_POSTER = ROOT / 'assets' / 'img' / 'films' / 'showreel-poster.webp'
REEL_STATE = ROOT / 'beheer' / 'showreel.json'
REEL_LOCK = threading.Lock()
REEL_INFO = {'busy': False, 'error': None}
REEL_MAX, REEL_LEN = 10, 22.0   # maximaal 10 fragmenten, samen ongeveer 22 seconden


def reel_clips(site):
    clips = []
    for p in site['projects']:
        v = ROOT / (p.get('video') or '')
        if p.get('hidden') or p.get('vertical') or not p.get('video') or not v.is_file() or v.stat().st_size == 0:
            continue
        start = p.get('reelStart')
        clips.append((p['id'], v, float(start) if isinstance(start, (int, float)) else None))
    return clips[:REEL_MAX]


def reel_signature(clips):
    return [[pid, int(v.stat().st_mtime), start] for pid, v, start in clips]


def reel_needs_update(site):
    clips = reel_clips(site)
    if len(clips) < 2:
        return False
    try:
        old = json.loads(REEL_STATE.read_text('utf-8'))
    except Exception:  # noqa
        old = None
    return old != reel_signature(clips) or not REEL.exists()


def build_showreel():
    """Maak de header-video opnieuw uit de huidige projecten (alleen als er iets veranderd is)."""
    with REEL_LOCK:
        site = load_site()
        if not reel_needs_update(site):
            return False
        REEL_INFO.update(busy=True, error=None)
        try:
            clips = reel_clips(site)
            seg = max(1.8, min(3.0, REEL_LEN / len(clips)))
            cmd, parts = ['ffmpeg', '-v', 'error', '-y'], []
            for i, (pid, v, chosen) in enumerate(clips):
                dur = probe(v)
                # zelf gekozen moment ("Moment voor header-video" in het beheer), anders een moment uit het midden
                start = max(0.0, min(dur * 0.4 if chosen is None else chosen, dur - seg - 0.1))
                cmd += ['-ss', f'{start:.2f}', '-t', f'{seg:.2f}', '-i', str(v)]
                parts.append(f'[{i}:v]scale=1600:900:force_original_aspect_ratio=increase,crop=1600:900,'
                             f'fps=25,setsar=1,format=yuv420p[v{i}]')
            graph = ';'.join(parts) + ';' + ''.join(f'[v{i}]' for i in range(len(clips))) + \
                f'concat=n={len(clips)}:v=1:a=0[out]'
            tmp = REEL.with_name('showreel-loop.tmp.mp4')
            run(cmd + ['-filter_complex', graph, '-map', '[out]', '-an', '-c:v', 'libx264', '-crf', '25',
                       '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)])
            tmp.replace(REEL)
            to_webp(REEL, REEL_POSTER, max_w=1600, ss=0.4)
            REEL_STATE.write_text(json.dumps(reel_signature(clips)), 'utf-8')
            return True
        except Exception as e:  # noqa
            REEL_INFO['error'] = str(e)
            REEL.with_name('showreel-loop.tmp.mp4').unlink(missing_ok=True)
            return False
        finally:
            REEL_INFO['busy'] = False


def build_showreel_async():
    threading.Thread(target=build_showreel, daemon=True).start()


ADD_LOCK = threading.Lock()   # zodat twee video's tegelijk elkaar niet overschrijven
ID_LOCK = threading.Lock()


def process_video(job_id, src, title):
    job = JOBS[job_id]
    def step(msg, pct):
        job.update(step=msg, pct=pct)
    try:
        with ID_LOCK:
            pid = unique_id(slugify(title), load_site())
            (ROOT / 'assets' / 'video' / f'{pid}.mp4').touch()  # naam meteen vastleggen
        dur = probe(src)
        step('Eerste frame bekijken', 5)
        stills_dir = ROOT / 'assets' / 'img' / 'stills'
        to_webp(src, stills_dir / f'{pid}-1.webp', ss=dur * 0.5 / 6)
        w, h = (int(x) for x in run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                     'stream=width,height', '-of', 'csv=p=0:s=x', str(stills_dir / f'{pid}-1.webp')]).strip().split('x'))
        vertical = h > w
        step('Webversie met geluid maken (kan even duren)', 15)
        scale = 'scale=720:-2' if vertical else 'scale=1280:-2'
        run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-map', '0:v:0', '-map', '0:a:0?', '-map_metadata', '-1', '-dn',
             '-vf', scale, '-c:v', 'libx264', '-crf', '24', '-preset', 'medium', '-pix_fmt', 'yuv420p',
             '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', str(ROOT / 'assets' / 'video' / f'{pid}.mp4')])
        web = ROOT / 'assets' / 'video' / f'{pid}.mp4'
        if web.stat().st_size > 90e6:  # GitHub weigert bestanden boven 100 MB: maak een lichtere versie
            step('Video is groot, lichtere versie maken', 60)
            small = 'scale=540:-2' if vertical else 'scale=960:-2'
            run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-map', '0:v:0', '-map', '0:a:0?', '-map_metadata', '-1', '-dn',
                 '-vf', small, '-c:v', 'libx264', '-crf', '28', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                 '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', str(web)])
            if web.stat().st_size > 95e6:
                web.unlink()
                raise RuntimeError('Deze video is te lang voor de site (meer dan 95 MB). Zet hem op YouTube en maak hier een kortere versie.')
        step('Preview-loop maken', 75)
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{dur * 0.25:.2f}', '-t', '6', '-i', str(src), '-an',
             '-vf', "scale='if(gt(iw,ih),720,-2)':'if(gt(iw,ih),-2,720)',fps=25", '-c:v', 'libx264', '-crf', '28',
             '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
             str(ROOT / 'assets' / 'previews' / f'{pid}.mp4')])
        step('Stills maken', 88)
        for k in range(2, 7):
            to_webp(src, stills_dir / f'{pid}-{k}.webp', ss=dur * (k - 0.5) / 6)
        m, s = divmod(round(dur), 60)
        project = {
            'id': pid, 'title': title, 'type': 'film', 'category': 'Film', 'year': time.strftime('%Y'),
            'client': 'Eigen werk', 'duration': f'{m}:{s:02d}',
            'cover': f'assets/img/stills/{pid}-2.webp', 'preview': f'assets/previews/{pid}.mp4',
            'video': f'assets/video/{pid}.mp4', 'vertical': vertical, 'hidden': False,
            'intro': '', 'credits': [['Concept, camera & montage', 'Loek Jorna']],
            'stills': [f'assets/img/stills/{pid}-{k}.webp' for k in range(1, 7)],
        }
        with ADD_LOCK:
            site = load_site()
            site['projects'].insert(0, project)
            save_site(site)
        step('Header-video bijwerken', 94)
        build_showreel()
        job.update(step='Klaar', pct=100, done=True, project=project)
    except Exception as e:  # noqa
        ph = ROOT / 'assets' / 'video' / f'{locals().get("pid", "")}.mp4'
        if locals().get('pid') and ph.exists() and ph.stat().st_size == 0:
            ph.unlink()  # lege plekhouder opruimen
        job.update(error=str(e), done=True)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, fmt, *args):
        if '/api/' in (args[0] if args else ''):
            super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local_only(self):
        host = (self.headers.get('Host') or '').split(':')[0]
        origin = self.headers.get('Origin')
        ok = host in ('127.0.0.1', 'localhost') and (not origin or re.match(r'^http://(127\.0\.0\.1|localhost):\d+$', origin))
        if not ok:
            self.send_json({'error': 'Alleen lokaal'}, 403)
        return ok

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == '/api/site':
            return self.send_json(load_site())
        if u.path.startswith('/api/jobs/'):
            return self.send_json(JOBS.get(u.path.rsplit('/', 1)[-1], {'error': 'Onbekend'}))
        if u.path == '/api/status':
            out = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True).stdout
            return self.send_json({'changes': len([l for l in out.splitlines() if l.strip()]),
                                   'reel': REEL_INFO})
        if u.path in ('/beheer', '/beheer/'):
            self.path = '/beheer/index.html'
        if self.headers.get('Range') and u.path.endswith(('.mp4', '.mov', '.webm')):
            return self.send_range(u.path)
        return super().do_GET()

    def send_range(self, path):
        """Video in stukjes sturen, zodat je in de beheerpagina kunt spoelen."""
        f = Path(self.translate_path(path))
        if not f.is_file():
            return self.send_error(404)
        size = f.stat().st_size
        m = re.match(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
        if not m or (not m.group(1) and not m.group(2)):
            return super().do_GET()
        if m.group(1):
            start = int(m.group(1)); end = int(m.group(2)) if m.group(2) else size - 1
        else:
            start = max(0, size - int(m.group(2))); end = size - 1
        end = min(end, size - 1)
        if start > end:
            self.send_response(416); self.send_header('Content-Range', f'bytes */{size}'); self.end_headers(); return
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(str(f)))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.send_header('Content-Length', str(end - start + 1))
        self.end_headers()
        with open(f, 'rb') as fh:
            fh.seek(start); left = end - start + 1
            try:
                while left > 0:
                    chunk = fh.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    self.wfile.write(chunk); left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def do_POST(self):
        if not self.local_only():
            return
        u = urlparse(self.path)
        q = parse_qs(u.query)
        length = int(self.headers.get('Content-Length') or 0)

        if u.path == '/api/site':
            site = json.loads(self.rfile.read(length) or b'{}')
            if not isinstance(site.get('projects'), list):
                return self.send_json({'error': 'Ongeldige gegevens'}, 400)
            save_site(site)
            reel = reel_needs_update(site)
            if reel:
                build_showreel_async()
            return self.send_json({'ok': True, 'reel': reel})

        if u.path == '/api/upload':
            kind = q.get('kind', ['video'])[0]
            name = Path(unquote(q.get('name', ['bestand'])[0])).name
            title = unquote(q.get('title', [Path(name).stem])[0]).strip() or Path(name).stem
            folder = INBOX / ('video' if kind == 'video' else 'foto')
            folder.mkdir(parents=True, exist_ok=True)
            dst = folder / name
            with open(dst, 'wb') as f:
                left = length
                while left > 0:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    f.write(chunk); left -= len(chunk)
            if kind == 'video':
                jid = uuid.uuid4().hex[:10]
                JOBS[jid] = {'step': 'Ontvangen', 'pct': 2, 'done': False}
                threading.Thread(target=process_video, args=(jid, dst, title), daemon=True).start()
                return self.send_json({'job': jid})
            # foto → webp in assets/img/foto
            base = slugify(Path(name).stem)
            out = ROOT / 'assets' / 'img' / 'foto' / f'{base}.webp'
            i = 2
            while out.exists():
                out = out.with_name(f'{base}-{i}.webp'); i += 1
            try:
                to_webp(dst, out, max_w=1800)
            except Exception as e:  # noqa
                return self.send_json({'error': str(e)}, 500)
            return self.send_json({'path': str(out.relative_to(ROOT))})

        if u.path == '/api/publish':
            body = json.loads(self.rfile.read(length) or b'{}')
            msg = (body.get('message') or 'Website bijgewerkt via beheer').strip()[:200]
            with REEL_LOCK:  # wacht tot een header-video die nog gemaakt wordt klaar is
                pass
            log = []
            for cmd in (['git', 'add', '-A'], ['git', 'commit', '-m', msg], ['git', 'push', 'origin', 'HEAD']):
                r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
                log.append(f'$ {" ".join(cmd[:2])}\n{(r.stdout + r.stderr).strip()}')
                if r.returncode != 0 and not (cmd[1] == 'commit' and 'nothing to commit' in r.stdout):
                    return self.send_json({'ok': False, 'log': '\n\n'.join(log)})
            return self.send_json({'ok': True, 'log': '\n\n'.join(log)})

        self.send_json({'error': 'Onbekend'}, 404)


if __name__ == '__main__':
    if not JS_OUT.exists() or JS_OUT.stat().st_mtime < DATA.stat().st_mtime:
        save_site(load_site())
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    url = f'http://localhost:{PORT}/beheer/'
    print(f'\n  Beheer draait op {url}\n  Website: http://localhost:{PORT}/\n  Stoppen: sluit dit venster of druk Ctrl+C\n')
    if not os.environ.get('BEHEER_NO_BROWSER'):
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
