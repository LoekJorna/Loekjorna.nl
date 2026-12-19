/* Loek Jorna — gedeelde code voor alle pagina's */
(() => {
  const pad = n => String(n).padStart(2, '0');
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  /* Socials komen uit het beheer (data/site.json → socials) */
  const CONTACT = Object.assign({
    email: 'loekjornamarketing@gmail.com',
    instagram: 'https://www.instagram.com/loekjorna/',
    tiktok: 'https://www.tiktok.com/@loek.jorna',
    youtube: 'https://www.youtube.com/@Loekj2rna'
  }, (window.SITE || {}).socials || {});
  const SOCIALS = [['youtube', 'YouTube'], ['instagram', 'Instagram'], ['tiktok', 'TikTok']]
    .filter(([k]) => CONTACT[k])
    .map(([k, name]) => {
      const m = CONTACT[k].match(/(@[^/?#]+)|instagram\.com\/([^/?#]+)/);
      return { k, name, url: CONTACT[k], handle: m ? (m[1] || '@' + m[2]) : name };
    });
  const socialLinks = cls => SOCIALS.map(o => `<a href="${esc(o.url)}" class="${cls}" target="_blank" rel="noopener">${o.name}</a>`).join('');
  const ALL = window.PROJECTS || [];
  const P = ALL.filter(p => !p.hidden); // zichtbaar op Werk
  const page = document.body.dataset.page;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const touch = matchMedia('(hover: none)').matches;

  /* ---------- Header + footer ---------- */
  const nav = [
    ['werk', 'index.html', 'Werk'],
    ['archief', 'archive.html', 'Archief'],
    ['over', 'over.html', 'Over'],
    ['contact', 'over.html#contact', 'Contact']
  ];
  const active = page === 'project' ? 'werk' : page;
  document.body.insertAdjacentHTML('afterbegin', `
    <a class="skip" href="${location.pathname}#main">Naar inhoud</a>
    <header class="top">
      <a href="index.html" class="logo" aria-label="Loek Jorna, naar Werk"><svg class="logo__mark" viewBox="0 0 256 256" aria-hidden="true"><g fill="currentColor"><path d="M24 80V24h56v32H56v24z"/><path d="M176 24h56v56h-32V56h-24z"/><path d="M24 100h32v100h56v32H24z"/><path d="M200 100h32v76a56 56 0 0 1-56 56h-32v-32h32a24 24 0 0 0 24-24z"/></g><circle cx="128" cy="124" r="22" fill="#d4161f"/></svg>LOEK<span>/</span>JORNA</a>
      <button class="menu-btn" aria-expanded="false" aria-controls="nav">Menu</button>
      <nav class="nav" id="nav">
        ${nav.map(([k, h, l]) => `<a href="${h}" class="nav__link${k === active ? ' is-active' : ''}">${l}</a>`).join('')}
      </nav>
    </header>`);
  document.body.insertAdjacentHTML('beforeend', `
    <footer class="foot">
      <span>© ${new Date().getFullYear()} · Creative director</span>
      <span class="foot__links">
        ${CONTACT.email ? `<a href="mailto:${esc(CONTACT.email)}">Email</a>` : ''}
        ${socialLinks('')}
      </span>
    </footer>`);

  const btn = document.querySelector('.menu-btn');
  btn.addEventListener('click', () => {
    const open = document.body.classList.toggle('menu-open');
    btn.setAttribute('aria-expanded', open);
    btn.textContent = open ? 'Sluit' : 'Menu';
  });
  document.querySelectorAll('.nav__link').forEach(a => a.addEventListener('click', () => {
    document.body.classList.remove('menu-open');
    btn.setAttribute('aria-expanded', false);
    btn.textContent = 'Menu';
  }));

  /* ---------- Zachte paginaovergang ---------- */
  requestAnimationFrame(() => document.body.classList.add('is-ready'));
  document.addEventListener('click', e => {
    const a = e.target.closest('a');
    if (!a || reduced || e.metaKey || e.ctrlKey || e.shiftKey || a.target === '_blank') return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin || url.pathname === location.pathname || a.hasAttribute('data-lb')) return;
    e.preventDefault();
    document.body.classList.remove('is-ready');
    setTimeout(() => (location.href = a.href), 280);
  });
  addEventListener('pageshow', e => e.persisted && document.body.classList.add('is-ready'));

  /* ---------- Lightbox (projectstills + archief) ---------- */
  let lbList = [], lbIdx = 0, lbEl;
  function lightbox(list, i) {
    lbList = list; lbIdx = i;
    if (!lbEl) {
      document.body.insertAdjacentHTML('beforeend', `
        <div class="lb" role="dialog" aria-modal="true" aria-label="Beeld vergroot">
          <img class="lb__img" alt="">
          <button class="lb__btn lb__close" aria-label="Sluiten">Sluit ✕</button>
          <button class="lb__btn lb__prev" aria-label="Vorige">←</button>
          <button class="lb__btn lb__next" aria-label="Volgende">→</button>
          <span class="lb__count"></span>
        </div>`);
      lbEl = document.querySelector('.lb');
      lbEl.addEventListener('click', e => { if (e.target === lbEl) closeLb(); });
      lbEl.querySelector('.lb__close').onclick = closeLb;
      lbEl.querySelector('.lb__prev').onclick = () => stepLb(-1);
      lbEl.querySelector('.lb__next').onclick = () => stepLb(1);
      addEventListener('keydown', e => {
        if (!lbEl.classList.contains('is-open')) return;
        if (e.key === 'Escape') closeLb();
        if (e.key === 'ArrowLeft') stepLb(-1);
        if (e.key === 'ArrowRight') stepLb(1);
      });
    }
    showLb();
    lbEl.classList.add('is-open');
    lbEl.querySelector('.lb__close').focus();
  }
  function showLb() {
    lbEl.querySelector('.lb__img').src = lbList[lbIdx];
    lbEl.querySelector('.lb__count').textContent = `${pad(lbIdx + 1)} / ${pad(lbList.length)}`;
  }
  function stepLb(d) { lbIdx = (lbIdx + d + lbList.length) % lbList.length; showLb(); }
  function closeLb() { lbEl.classList.remove('is-open'); }

  /* ---------- Hover-previews (video speelt bij hover / in beeld op mobiel) ---------- */
  function wirePreview(tile) {
    const v = tile.querySelector('video');
    if (!v) return;
    const play = () => {
      if (!v.src) v.src = v.dataset.src;
      v.play().then(() => tile.classList.add('is-playing')).catch(() => {});
    };
    const stop = () => { tile.classList.remove('is-playing'); v.pause(); };
    if (touch) {
      new IntersectionObserver(([en]) => (en.intersectionRatio > 0.6 ? play() : stop()), { threshold: [0, 0.6] }).observe(tile);
    } else {
      tile.addEventListener('mouseenter', play);
      tile.addEventListener('mouseleave', stop);
      tile.addEventListener('focusin', play);
      tile.addEventListener('focusout', stop);
    }
  }

  /* ---------- WERK: mozaïekgrid ---------- */
  function renderWork() {
    const grid = document.querySelector('.work');
    const cnt = document.querySelector('.work-head__count');
    if (cnt) cnt.textContent = `${pad(P.length)} projecten · ${[...new Set(P.map(p => p.category))].slice(0, 4).join(' · ')}`;
    grid.innerHTML = P.map((p, i) => `
      <article class="tile" style="--d:${i * 70}ms">
        <a href="werk/${p.id}.html" class="tile__media" aria-label="${esc(p.title)} bekijken">
          <img src="${p.cover}" alt="" ${i < 3 ? 'fetchpriority="high"' : 'loading="lazy"'}>
          ${reduced ? '' : `<video muted loop playsinline preload="none" data-src="${p.preview}"></video>`}
        </a>
        <div class="tile__cap">
          <span class="tile__no">${pad(i + 1)}</span>
          <div>
            <h2 class="tile__title"><a href="werk/${p.id}.html">${esc(p.title)}</a></h2>
            <p class="tile__meta">${esc(p.category)} · ${p.year}</p>
          </div>
        </div>
      </article>`).join('');

    /* Plaatsing in blokken van 6 (groot / klein / klein / groot / klein / klein), elk blok gespiegeld. */
    const tiles = [...grid.children];
    const place = (el, c, cs, r, rs) => {
      el.style.gridColumn = `${c} / span ${cs}`;
      el.style.gridRow = `${r} / span ${rs}`;
      el.classList.toggle('tile--big', cs > 1);
    };
    let row = 1, i = 0, block = 0;
    while (i < tiles.length) {
      const left = tiles.length - i, m = block % 2 === 1;
      const L = m ? 3 : 1, R = m ? 1 : 3; // kolom van groot / klein deel
      if (left >= 6) {
        place(tiles[i], L, 2, row, 2);
        place(tiles[i + 1], R, 1, row, 1);
        place(tiles[i + 2], R + 1, 1, row, 1);
        place(tiles[i + 3], R, 2, row + 1, 2);
        place(tiles[i + 4], L, 1, row + 2, 1);
        place(tiles[i + 5], L + 1, 1, row + 2, 1);
        i += 6; row += 3;
      } else if (left >= 3) {
        place(tiles[i], L, 2, row, 2);
        place(tiles[i + 1], R, 2, row, 1);
        place(tiles[i + 2], R, 2, row + 1, 1);
        i += 3; row += 2;
      } else if (left === 2) {
        place(tiles[i], 1, 2, row, 2);
        place(tiles[i + 1], 3, 2, row, 2);
        i += 2; row += 2;
      } else {
        place(tiles[i], 1, 4, row, 2);
        i += 1; row += 2;
      }
      block++;
    }
    tiles.forEach(wirePreview);
  }

  /* ---------- WERK: blok 'Volg mee' ---------- */
  function renderSocials() {
    const box = document.querySelector('.socials__row');
    if (!box) return;
    if (!SOCIALS.length) { box.closest('.socials').remove(); return; }
    box.innerHTML = SOCIALS.map(o => `
      <a href="${esc(o.url)}" class="soc soc--${o.k}" target="_blank" rel="noopener">
        <span class="soc__icon" aria-hidden="true"></span>
        <span class="soc__name">${o.name}</span>
        <span class="soc__handle">${esc(o.handle)}</span>
        <span class="soc__go" aria-hidden="true">↗</span>
      </a>`).join('');
  }

  /* ---------- PROJECT ---------- */
  function renderProject() {
    const id = document.body.dataset.id || new URLSearchParams(location.search).get('id');
    const p = ALL.find(p => p.id === id) || P[0];
    /* Oude adressen (project.html?id=...) naar de vaste projectpagina sturen */
    if (!document.body.dataset.id && p && location.protocol !== 'file:') { location.replace(`werk/${p.id}.html${location.hash}`); return; }
    const L = p.hidden ? ALL : P, idx = L.indexOf(p);
    if (!p) return;
    document.title = `${p.title} — ${p.category} door Loek Jorna`;
    const desc = (p.intro || `${p.title}: ${String(p.category || "film").toLowerCase()} van Loek Jorna (${p.year}).`).slice(0, 160);
    const setMeta = (sel, attr, val) => { const m = document.querySelector(sel); if (m) m.setAttribute(attr, val); };
    setMeta('meta[name="description"]', 'content', desc);
    setMeta('meta[property="og:description"]', 'content', desc);
    setMeta('meta[property="og:title"]', 'content', document.title);
    setMeta('meta[property="og:image"]', 'content', 'https://loekjorna.nl/' + p.cover);
    if (!document.querySelector('link[rel="canonical"]')) { const can = document.createElement('link'); can.rel = 'canonical'; can.href = `https://loekjorna.nl/werk/${p.id}.html`; document.head.append(can); }
    const prev = L[(idx - 1 + L.length) % L.length], next = L[(idx + 1) % L.length];
    const meta = [['Categorie', p.category], ['Jaar', p.year], [p.type === 'foto' ? 'Opdrachtgever' : 'Opdrachtgever', p.client]];
    if (p.duration) meta.push(['Duur', p.duration]);

    document.querySelector('.project').innerHTML = `
      <div class="player${p.vertical ? ' player--vertical' : ''}${p.type === 'foto' ? ' player--photo' : ''}">
        ${p.type === 'film'
          ? `<video src="${p.video}" poster="${p.cover}" playsinline preload="metadata"></video>
             <button class="player__play" aria-label="Speel ${esc(p.title)} af"><span>▶</span></button>`
          : `<img src="${p.cover}" alt="${esc(p.title)}">`}
      </div>

      <section class="info">
        <div class="info__main">
          <h1 class="info__title">${esc(p.title)}</h1>
          <dl class="info__meta">${meta.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
        </div>
        <p class="info__intro">${esc(p.intro)}</p>
      </section>

      <section class="credits">
        <h2 class="label">Credits</h2>
        <dl>${p.credits.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
      </section>

      <section class="stills${p.type === 'foto' ? ' stills--photo' : ''}${p.vertical ? ' stills--vertical' : ''}">
        ${p.stills.map((s, i) => `<a href="${s}" class="still" data-lb="${i}"><img src="${s}" alt="Still ${i + 1} uit ${esc(p.title)}" loading="lazy"></a>`).join('')}
      </section>

      <nav class="pager" aria-label="Andere projecten">
        <a href="werk/${prev.id}.html" class="pager__link"><span class="label">← Vorige</span>${esc(prev.title)}</a>
        <a href="werk/${next.id}.html" class="pager__link pager__link--next"><span class="label">Volgende →</span>${esc(next.title)}</a>
      </nav>`;

    const v = document.querySelector('.player video');
    if (v) {
      const b = document.querySelector('.player__play');
      b.onclick = () => { v.controls = true; v.play(); };
      v.addEventListener('play', () => document.querySelector('.player').classList.add('is-playing'));
    }
    document.querySelectorAll('.still').forEach(a => a.addEventListener('click', e => {
      e.preventDefault(); lightbox(p.stills, +a.dataset.lb);
    }));
  }

  
  function renderArchive() {
    const stage = document.querySelector('.canvas');
    const world = stage.querySelector('.canvas__world');
    /* Elke still wordt een indexkaart met catalogusnummer (op volgorde van de projecten) */
    let no = 0;
    const items = [];
    P.forEach(p => (p.stills || []).forEach((src, j) => items.push({ src, p, j, n: p.stills.length, no: ++no })));
    (window.ARCHIVE_EXTRA || []).forEach((src, j, all) => items.push({ src, p: { title: 'Los materiaal', category: 'Diversen', year: '', client: '' }, j, n: all.length, no: ++no }));
    const nr = n => 'LJ ' + String(n).padStart(4, '0');
    const imgs = items;
    // vaste "willekeur" zodat de indeling bij elk bezoek hetzelfde is
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = imgs.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [imgs[i], imgs[j]] = [imgs[j], imgs[i]]; }

    const cols = 9, cellW = 360, cellH = 360;
    const rows = Math.ceil(imgs.length / cols);
    const W = cols * cellW, H = rows * cellH;
    world.style.width = W + 'px';
    world.style.height = H + 'px';
    world.innerHTML = imgs.map((src, i) => {
      const c = i % cols, r = Math.floor(i / cols);
      const it = src, p = it.p;
      const w = 210 + Math.round(rnd() * 70);
      const x = c * cellW + rnd() * (cellW - w), y = r * cellH + rnd() * (cellH - w * 1.05);
      const rot = (rnd() * 8 - 4).toFixed(1);
      return `<button class="card" style="left:${x}px;top:${y}px;width:${w}px;--r:${rot}deg;--d:${(i % 12) * 60}ms" data-i="${i}" aria-label="Still ${it.j + 1} van ${esc(p.title)} vergroten">
        <span class="card__head"><span>${esc(p.title)}</span><span>${nr(it.no)}</span></span>
        <img src="${it.src}" alt="" loading="lazy" draggable="false">
        <span class="card__meta"><span>Still ${it.j + 1}/${it.n}${p.category ? ' · ' + esc(p.category) : ''}</span><span>${p.year ? p.year + '/' : ''}${String(it.no).padStart(4, '0')}</span></span>
        ${p.client ? `<span class="card__client">Opdrachtgever: ${esc(p.client)}</span>` : ''}
        <span class="card__hole" aria-hidden="true"></span></button>`;
    }).join('');
    world.querySelectorAll('img').forEach(im => {
      const done = () => im.closest('.card').classList.add('is-in');
      im.complete ? done() : im.addEventListener('load', done);
    });

    // pannen met slepen + traagheid, of met scrollwiel/trackpad
    let x = 0, y = 0, vx = 0, vy = 0, down = false, moved = 0, lx = 0, ly = 0, raf;
    const clamp = () => {
      const minX = Math.min(0, stage.clientWidth - W - 80), minY = Math.min(0, stage.clientHeight - H - 80);
      x = Math.max(minX, Math.min(80, x)); y = Math.max(minY, Math.min(80, y));
    };
    const draw = () => { clamp(); world.style.transform = `translate3d(${x}px,${y}px,0)`; };
    x = (stage.clientWidth - W) / 2; y = (stage.clientHeight - H) / 2; draw();

    const glide = () => {
      vx *= 0.94; vy *= 0.94; x += vx; y += vy; draw();
      if (Math.abs(vx) + Math.abs(vy) > 0.3) raf = requestAnimationFrame(glide);
    };
    stage.addEventListener('pointerdown', e => {
      down = true; moved = 0; lx = e.clientX; ly = e.clientY; vx = vy = 0;
      cancelAnimationFrame(raf); stage.classList.add('is-dragging');
    });
    addEventListener('pointermove', e => {
      if (!down) return;
      const dx = e.clientX - lx, dy = e.clientY - ly;
      lx = e.clientX; ly = e.clientY; moved += Math.abs(dx) + Math.abs(dy);
      x += dx; y += dy; vx = dx; vy = dy; draw();
    });
    addEventListener('pointerup', () => {
      if (!down) return;
      down = false; stage.classList.remove('is-dragging');
      if (!reduced) raf = requestAnimationFrame(glide);
    });
    stage.addEventListener('wheel', e => { e.preventDefault(); x -= e.deltaX; y -= e.deltaY; draw(); }, { passive: false });
    addEventListener('resize', draw);
    addEventListener('keydown', e => {
      const k = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
      if (k && !document.querySelector('.lb.is-open')) { x += k[0]; y += k[1]; draw(); }
    });
    world.addEventListener('click', e => {
      const c = e.target.closest('.card');
      if (c && moved < 6) lightbox(imgs.map(it => it.src), +c.dataset.i);
    });
  }

  /* ---------- Contactformulier (FormSubmit, zonder pagina te verlaten) ---------- */
  function wireForm() {
    const f = document.getElementById('contact-form');
    if (!f) return;
    const status = f.querySelector('.form__status');
    const b = f.querySelector('button[type=submit]');
    /* Knop → rondje → vinkje: één vorm die verandert (motion-effects, 01) */
    b.innerHTML = `<span class="form__label">${b.textContent}</span>
      <svg class="form__icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M7.5 12.4l3 3 6-6.4"/></svg>`;
    const full = () => b.offsetWidth;
    const morph = state => {
      if (state === 'idle') {
        b.style.width = (b.dataset.w || full()) + 'px';
        b.classList.remove('is-sending', 'is-sent', 'is-error');
        b.addEventListener('transitionend', () => { if (!b.classList.contains('is-sending')) b.style.width = ''; }, { once: true });
        return;
      }
      if (state === 'sending') {
        b.dataset.w = full();
        b.style.width = b.dataset.w + 'px';
        void b.offsetWidth; // eerst de huidige breedte vastzetten, dan pas krimpen
        b.style.width = b.offsetHeight + 'px';
      }
      b.classList.toggle('is-sending', state === 'sending');
      b.classList.toggle('is-sent', state === 'sent');
      b.classList.toggle('is-error', state === 'error');
    };
    f.addEventListener('submit', async e => {
      e.preventDefault();
      b.disabled = true; morph('sending'); status.textContent = 'Versturen…';
      let ok = false;
      /* FormSubmit doet er soms ruim 45 seconden over: vertel dat, en stop na 90 seconden */
      const ctrl = new AbortController();
      const slow = setTimeout(() => { status.textContent = 'Je bericht is onderweg. Dit kan een minuutje duren, laat deze pagina even open.'; }, 5000);
      const stop = setTimeout(() => ctrl.abort(), 90000);
      try {
        const res = await fetch(f.action.replace('formsubmit.co/', 'formsubmit.co/ajax/'), {
          method: 'POST', headers: { Accept: 'application/json' }, body: new FormData(f), signal: ctrl.signal
        });
        /* FormSubmit geeft soms HTTP 200 terug terwijl er niets verstuurd is: kijk daarom ook naar "success" */
        const data = await res.json().catch(() => ({}));
        ok = res.ok && String(data.success) === 'true';
      } catch {}
      clearTimeout(slow); clearTimeout(stop);
      if (ok) {
        f.reset(); morph('sent'); status.textContent = 'Verstuurd. Ik reageer meestal binnen een paar dagen.';
        setTimeout(() => { morph('idle'); b.disabled = false; }, 2800);
      } else {
        morph('error');
        /* Wat iemand al typte gaat mee in de mail, zodat niets opnieuw hoeft */
        const d = new FormData(f);
        const mail = `mailto:${CONTACT.email}?subject=${encodeURIComponent(d.get('onderwerp') || 'Bericht via loekjorna.nl')}&body=${encodeURIComponent(`${d.get('bericht') || ''}\n\n${d.get('naam') || ''}${d.get('bedrijf') ? `, ${d.get('bedrijf')}` : ''}`)}`;
        status.innerHTML = `Ik kreeg geen bevestiging. Mail me direct: <a href="${esc(mail)}">${esc(CONTACT.email)}</a>`;
        setTimeout(() => { morph('idle'); b.disabled = false; }, 600);
      }
    });
  }

  /* Hero-teksten uit het beheer */
  const H = (window.SITE || {}).hero || {};
  document.querySelectorAll('[data-hero]').forEach(el => { if (H[el.dataset.hero]) el.textContent = H[el.dataset.hero]; });

  document.querySelectorAll('[data-socials]').forEach(el => (el.innerHTML = socialLinks('')));
  const ph = ((window.SITE || {}).about || {}).photo, phEl = document.querySelector('[data-about-photo]');
  if (ph && phEl) phEl.src = ph;
  if (page === 'werk') { renderWork(); renderSocials(); }
  if (page === 'project') renderProject();
  if (page === 'archief') renderArchive();
  if (page === 'over') wireForm();
})();

/* Header krijgt achtergrond zodra je onder de showreel scrolt */
addEventListener('scroll', () => document.body.classList.toggle('scrolled', scrollY > innerHeight * 0.5), { passive: true });
