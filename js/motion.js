/* Loek Jorna — motion (naar de motion-effects skill: 16 Particle logo, 12 Image reveal, 09 Masked type)
   Kleuren en timing staan ook in MOTION.md. Wie "minder beweging" aan heeft staan, ziet alles meteen stil. */
(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const C = { bg: '#0b1a2e', fg: '#f2f1ec', accent: '#d4161f' };
  const ease = t => (t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2); // cubic in-out
  const clamp01 = t => Math.min(1, Math.max(0, t));

  /* ---------- 12 Image reveal: lamellen over de Werk-tegels ---------- */
  const tiles = document.querySelectorAll('.tile__media');
  if (tiles.length && !reduced && 'IntersectionObserver' in window) {
    tiles.forEach(m => {
      m.insertAdjacentHTML('beforeend', `<span class="slats" aria-hidden="true">${
        Array.from({ length: 7 }, (_, i) => `<i style="--s:${i}"></i>`).join('')}</span>`);
    });
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return;
      e.target.classList.add('is-revealed');
      io.unobserve(e.target);
    }), { threshold: .25 });
    tiles.forEach(m => io.observe(m));
  }

  /* ---------- 09 Masked type: hero-titel vult zich van onder naar boven ---------- */
  const title = document.querySelector('.hero__title');
  if (title && !reduced) document.body.classList.add('motion-mask');
  const go = () => document.body.classList.add('motion-go');

  /* ---------- 16 Particle logo: één keer per bezoek ---------- */
  let seen = false;
  try { seen = sessionStorage.getItem('lj-intro') === '1'; sessionStorage.setItem('lj-intro', '1'); } catch (e) {}
  const mark = document.querySelector('.logo__mark');
  if (reduced || seen || !mark) return go();

  document.body.classList.add('intro-on');
  const cv = document.createElement('canvas');
  cv.className = 'intro';
  cv.setAttribute('aria-hidden', 'true');
  document.body.appendChild(cv);
  const ctx = cv.getContext('2d');
  let W, H, dpr;
  const size = () => {
    dpr = Math.min(devicePixelRatio || 1, 2);
    W = innerWidth; H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr;
  };
  size();
  addEventListener('resize', size);

  /* Punten op een raster binnen de echte vorm van het logo */
  const STEP = 7;
  const off = document.createElement('canvas');
  off.width = off.height = 256;
  const o = off.getContext('2d');
  ['M24 80V24h56v32H56v24z', 'M176 24h56v56h-32V56h-24z', 'M24 100h32v100h56v32H24z',
   'M200 100h32v76a56 56 0 0 1-56 56h-32v-32h32a24 24 0 0 0 24-24z'].forEach(d => o.fill(new Path2D(d)));
  const shape = o.getImageData(0, 0, 256, 256).data;
  let seed = 7; // vaste "willekeur", dus elke keer identiek
  const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  const dots = [];
  const add = (x, y, red) => dots.push({ x, y, red, sx: rnd(), sy: rnd(), j: rnd(), bend: rnd() - .5 });
  for (let y = STEP / 2; y < 256; y += STEP)
    for (let x = STEP / 2; x < 256; x += STEP) {
      const dx = x - 128, dy = y - 124;
      if (dx * dx + dy * dy <= 22 * 22) add(x, y, true);
      else if (shape[((y | 0) * 256 + (x | 0)) * 4 + 3] > 128) add(x, y, false);
    }
  dots.forEach(d => (d.t0 = d.sx * .75 + d.j * .35)); // links eerst, met een beetje speling

  const FLY = 1.0, MOVE = 2.2, HOLD = 2.75, DOCK = 3.45; // seconden
  let start = 0;
  let done = false;

  function frame(now) {
    if (done) return;
    if (!start) start = now;
    const t = (now - start) / 1000;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    /* Waar het logo staat: groot in het midden, daarna naar het logo in de header */
    const S = Math.min(W, H) * .34;
    let cx = W / 2 - S / 2, cy = H / 2 - S / 2 - 18, s = S / 256;
    const k = ease(clamp01((t - HOLD) / (DOCK - HOLD)));
    const r = mark.getBoundingClientRect();
    if (k > 0) {
      cx += (r.left - cx) * k; cy += (r.top - cy) * k;
      s += (r.width / 256 - s) * k;
    }
    ctx.globalAlpha = 1 - k;
    ctx.fillStyle = C.bg;
    ctx.fillRect(0, 0, W, H);
    ctx.globalAlpha = 1;

    /* Vage stippellijn van het logo waar de punten heen gaan */
    const ghost = .22 * (1 - clamp01((t - 1.2) / .8));
    if (ghost > 0) {
      ctx.save();
      ctx.translate(cx, cy); ctx.scale(s, s);
      ctx.setLineDash([4, 6]); ctx.lineWidth = 1 / s;
      ctx.strokeStyle = `rgba(242,241,236,${ghost})`;
      ['M24 80V24h56v32H56v24z', 'M176 24h56v56h-32V56h-24z', 'M24 100h32v100h56v32H24z',
       'M200 100h32v76a56 56 0 0 1-56 56h-32v-32h32a24 24 0 0 0 24-24z'].forEach(d => ctx.stroke(new Path2D(d)));
      ctx.restore();
    }

    const pos = (d, tt) => {
      const p = ease(clamp01((tt - d.t0) / FLY));
      const ax = d.sx * W * .55 + W * .02, ay = d.sy * H; // start: verspreid, vooral links
      const bx = cx + d.x * s, by = cy + d.y * s;
      const mx = (ax + bx) / 2 - (by - ay) * d.bend * .35, my = (ay + by) / 2 + (bx - ax) * d.bend * .35;
      const q = 1 - p; // boog: kwadratische curve
      return [q * q * ax + 2 * q * p * mx + p * p * bx, q * q * ay + 2 * q * p * my + p * p * by, p];
    };
    const rad = Math.max(.9, STEP * s * .36);
    for (const d of dots) {
      const [x, y, p] = pos(d, t);
      if (p > 0 && p < 1) { // kort spoor achter elke punt
        for (let i = 1; i <= 3; i++) {
          const [tx, ty] = pos(d, t - i * .028);
          ctx.globalAlpha = .18 / i;
          ctx.fillStyle = d.red ? C.accent : C.fg;
          ctx.beginPath(); ctx.arc(tx, ty, rad, 0, 7); ctx.fill();
        }
      }
      ctx.globalAlpha = .35 + .65 * p;
      ctx.fillStyle = d.red ? C.accent : C.fg;
      ctx.beginPath(); ctx.arc(x, y, rad, 0, 7); ctx.fill();
    }
    ctx.globalAlpha = 1;

    /* Naam onder het logo, en een dunne lijn die in de pauze blijft leven */
    const lab = clamp01((t - 1.5) / .5) * (1 - k);
    if (lab > 0) {
      const ly = cy + 256 * s + 34;
      ctx.fillStyle = `rgba(242,241,236,${lab})`;
      ctx.font = '700 13px "Space Mono", monospace';
      ctx.textAlign = 'center';
      ctx.fillText('LOEK / JORNA', W / 2, ly);
      const lw = 120 * ease(clamp01((t - 1.7) / (HOLD - 1.7)));
      ctx.fillStyle = `rgba(212,22,31,${lab})`;
      ctx.fillRect(W / 2 - 60, ly + 14, lw, 1);
    }

    if (t >= DOCK) return finish();
    requestAnimationFrame(frame);
  }

  function finish() {
    if (done) return;
    done = true;
    document.body.classList.remove('intro-on');
    cv.remove();
    removeEventListener('resize', size);
    go();
  }
  ['click', 'keydown', 'wheel', 'touchstart'].forEach(ev => addEventListener(ev, finish, { once: true, passive: true }));
  (document.fonts ? document.fonts.load('700 13px "Space Mono"') : Promise.resolve())
    .catch(() => {}).then(() => requestAnimationFrame(frame));
})();
