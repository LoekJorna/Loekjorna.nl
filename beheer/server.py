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


def write_sitemap(site):
    """sitemap.xml voor Google: vaste pagina's + elk zichtbaar project."""
    base = 'https://loekjorna.nl/'
    urls = [base, base + 'over.html', base + 'archive.html']
    urls += [f"{base}project.html?id={p['id']}" for p in site['projects'] if not p.get('hidden')]
    day = time.strftime('%Y-%m-%d')
    body = ''.join(f'  <url><loc>{u}</loc><lastmod>{day}</lastmod></url>\n' for u in urls)
    (ROOT / 'sitemap.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + body + '</urlset>\n', 'utf-8')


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
            return self.send_json({'changes': len([l for l in out.splitlines() if l.strip()])})
        if u.path in ('/beheer', '/beheer/'):
            self.path = '/beheer/index.html'
        return super().do_GET()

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
            return self.send_json({'ok': True})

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
