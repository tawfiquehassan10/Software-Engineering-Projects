const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const stage = document.getElementById('stage');
const backdrop = document.getElementById('backdrop');
const detail = document.getElementById('detail');
const SIDES = ['software', 'studio'];
const LABEL = { software: 'Software portfolio', studio: 'Graphics portfolio' };

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) key in node ? node[key] = value : node.setAttribute(key, value);
  node.append(...children.filter(Boolean));
  return node;
}
const arrow = right => el('span', { className: 'arrow', 'aria-hidden': 'true' }, right ? '→' : '←');
const links = () => Object.entries(CONTENT.links).filter(([, href]) => href)
  .map(([label, href]) => el('a', { href, target: '_blank', rel: 'noopener' }, label));

/* ---------- Pages ---------- */
function thumb(item, seed, side) {
  const src = item.thumb || item.image;
  if (src) return el('img', { className: 'thumb', src, alt: '', loading: 'lazy' });
  const canvas = el('canvas', { className: 'thumb', 'aria-hidden': 'true' });
  drawFolds(canvas, { w: 160, h: 90, seed: seed * 1.9 + 1, scale: 3, depth: 1.3, blend: side === 'studio' ? 1 : 0 });
  return canvas;
}

function card(item, i, side) {
  const open = el('button', { type: 'button' }, item.title);
  const node = el('article', { className: 'card' },
    thumb(item, i + (side === 'studio' ? 6 : 0), side),
    el('p', { className: 'kind' }, item.kind),
    el('h3', {}, open),
    el('p', { className: 'excerpt' }, item.sections[0][1]),
    el('p', { className: 'more' }, 'View details ', arrow(true)));
  open.addEventListener('click', () => showDetail(item, i, side));
  // Tilt towards the pointer, with the light following it.
  node.addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse') return;
    const r = node.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    node.style.setProperty('--x', x * 100 + '%');
    node.style.setProperty('--y', y * 100 + '%');
    if (!reduced.matches) node.style.transform = `perspective(900px) rotateX(${(.5 - y) * 7}deg) rotateY(${(x - .5) * 7}deg) translateY(-4px)`;
  });
  node.addEventListener('pointerleave', () => { node.style.transform = ''; });
  return node;
}

function page(side) {
  const c = CONTENT[side], p = text => el('p', {}, text);
  const portrait = CONTENT.photo
    ? el('img', { src: CONTENT.photo, alt: 'Tawfique Hassan' })
    : el('span', { className: 'monogram' }, 'Photo');
  return el('div', { className: 'page', id: side, hidden: true },
    el('section', { className: 'hero wrap' },
      el('div', {},
        el('h1', { tabIndex: -1 }, 'Tawfique Hassan'),
        el('p', { className: 'role' }, c.role),
        ...c.intro.map(p),
        el('div', { className: 'actions' },
          el('a', { className: 'button solid', href: `#${side}-work` }, side === 'software' ? 'See the projects' : 'See the work'),
          el('button', { type: 'button', className: 'button', 'data-switch': '' }))),
      el('aside', {},
        el('div', { className: 'portrait' }, portrait),
        el('dl', { className: 'facts' }, ...c.facts.map(([term, main, sub]) =>
          el('div', {}, el('dt', {}, term), el('dd', {}, main), sub && el('dd', { className: 'sub' }, sub)))))),
    el('section', { className: 'about', id: `${side}-about` },
      el('div', { className: 'wrap split' }, el('h2', {}, 'About'), el('div', {}, ...c.about.map(p)))),
    el('section', { className: 'work wrap', id: `${side}-work` },
      el('h2', {}, c.workTitle), el('p', { className: 'intro' }, c.workIntro),
      el('div', { className: 'cards' }, ...c.work.map((item, i) => card(item, i, side)))),
    el('footer', { className: 'contact', id: `${side}-contact` },
      el('div', { className: 'wrap split' }, el('h2', {}, 'Get in touch'),
        el('div', {}, p(LOREM[1]), el('p', { className: 'links' }, ...links())))));
}

function showDetail(item, i, side) {
  let media;
  if (item.youtube) media = el('iframe', { src: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(item.youtube)}`, title: item.title, allowFullscreen: true });
  else if (item.video) media = el('video', { src: item.video, controls: true, playsInline: true, poster: item.thumb || '' });
  else media = thumb(item, i + (side === 'studio' ? 6 : 0), side);
  if (media.tagName === 'IMG') media.alt = item.title;
  const close = el('button', { type: 'button', className: 'button' }, 'Close');
  close.addEventListener('click', () => detail.close());
  detail.replaceChildren(el('div', { className: 'sheet' }, media,
    el('p', { className: 'kind' }, item.kind),
    el('h2', { id: 'detail-title' }, item.title),
    ...item.sections.flatMap(([heading, text]) => [el('h3', {}, heading), el('p', {}, text)]),
    el('ul', { className: 'tags' }, ...item.tags.map(t => el('li', {}, t))),
    el('div', { className: 'actions' },
      item.demo && el('a', { className: 'button solid', href: item.demo }, 'Open it'),
      item.code && el('a', { className: 'button', href: item.code }, 'Read the code'), close)));
  detail.showModal();
  detail.scrollTop = 0;
}
detail.addEventListener('click', e => { if (e.target === detail) detail.close(); });
detail.addEventListener('close', () => detail.replaceChildren()); // stops any playing video

const pages = Object.fromEntries(SIDES.map(s => [s, page(s)]));
stage.append(...Object.values(pages));
document.querySelectorAll('[data-link]').forEach(a => {
  const href = CONTENT.links[a.dataset.link];
  href ? a.href = href : a.remove();
});

/* ---------- Switching sides ---------- */
let side, moving = false, pan = 0;
const scrolls = { software: 0, studio: 0 };

function label(current) {
  const other = current === 'software' ? 'studio' : 'software', right = other === 'studio';
  document.body.dataset.side = current;
  document.title = current === 'software' ? 'Tawfique Hassan | Software and AI engineering' : 'Tawfique Hassan | Video and graphics';
  document.querySelectorAll('[data-switch]').forEach(b =>
    b.replaceChildren(...(right ? [LABEL[other], ' ', arrow(true)] : [arrow(false), ' ', LABEL[other]])));
  document.querySelector('.name').href = '#' + current;
  document.querySelectorAll('[data-section]').forEach(a => {
    a.href = `#${current}-${a.dataset.section}`;
    if (a.dataset.section === 'work') a.textContent = CONTENT[current].workTitle;
  });
}

async function go(next) {
  if (moving || next === side) return;
  moving = true;
  const out = pages[side], into = pages[next], dir = next === 'studio' ? 1 : -1;
  const hadFocus = out.contains(document.activeElement);
  scrolls[side] = scrollY;
  // Pin the outgoing page where it is, so each side keeps its own scroll position.
  Object.assign(out.style, { position: 'fixed', top: -scrollY + 'px', left: 0, right: 0 });
  into.hidden = false;
  side = next;
  label(side);
  scrollTo({ top: scrolls[next], behavior: 'instant' });
  // With reduced motion on, a short drift and fade keeps the direction without the full sweep.
  const soft = reduced.matches, far = soft ? '72px' : '100vw';
  const timing = { duration: soft ? 450 : 800, easing: 'cubic-bezier(.65, 0, .2, 1)', fill: 'both' };
  const x = d => `translateX(calc(${d} * ${far}))`;
  const moves = [
    out.animate([{ transform: x(0), opacity: 1 }, { transform: x(-dir), opacity: 0 }], timing),
    into.animate([{ transform: x(dir), opacity: soft ? 0 : .3 }, { transform: x(0), opacity: 1 }], timing)
  ];
  slideBackdrop(timing.duration);
  await Promise.allSettled(moves.map(m => m.finished));
  out.hidden = true;
  out.removeAttribute('style');
  moves.forEach(m => m.cancel());
  if (hadFocus) into.querySelector('h1').focus({ preventScroll: true });
  moving = false;
  go(fromHash()); // Back or Forward may have been pressed mid-slide
}

document.addEventListener('click', e => {
  if (!e.target.closest('[data-switch]') || moving) return;
  const next = side === 'software' ? 'studio' : 'software';
  history.pushState(null, '', '#' + next);
  go(next);
});
const fromHash = () => location.hash.startsWith('#studio') ? 'studio' : 'software';
addEventListener('popstate', () => go(fromHash()));

/* ---------- Backdrop ---------- */
let time = 0, last = 0;
function paint() {
  const w = 200, h = Math.max(80, Math.min(420, Math.round(w * innerHeight / innerWidth)));
  drawFolds(backdrop, { w, h, seed: .6, shift: reduced.matches ? 0 : pan * .9, time, scale: 3.1, depth: 1, blend: pan });
}
function slideBackdrop(duration) {
  const from = pan, to = side === 'studio' ? 1 : 0, start = performance.now();
  (function step(now) {
    const t = Math.min(1, Math.max(0, (now - start) / duration));
    pan = from + (to - from) * t * t * (3 - 2 * t);
    paint();
    if (t < 1) requestAnimationFrame(step);
  })(start);
}
function drift(now) {
  if (now - last > 50 && !moving && !reduced.matches) {
    time += Math.min(.1, (now - last) / 1000) * .07;
    last = now;
    paint();
  }
  requestAnimationFrame(drift);
}
addEventListener('resize', paint);

side = fromHash();
pan = side === 'studio' ? 1 : 0;
pages[side].hidden = false;
label(side);
paint();
requestAnimationFrame(drift);
if (location.hash.includes('-')) document.querySelector(location.hash)?.scrollIntoView({ behavior: 'instant' });
