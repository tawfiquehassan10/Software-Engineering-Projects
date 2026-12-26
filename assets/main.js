const root = document.documentElement;
const bar = document.getElementById('bar');
const sides = {
  engineering: document.getElementById('side-engineering'),
  studio: document.getElementById('side-studio')
};
const buttons = [...bar.querySelectorAll('button')];

/* ---------- Content ---------- */
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

document.querySelectorAll('[data-links]').forEach(list => {
  for (const [label, href] of Object.entries(CONTENT.links)) {
    if (href) list.append(el('li', {}, el('a', { href }, label)));
  }
});

document.getElementById('projects').append(...CONTENT.projects.map(p => {
  const go = el('p', { className: 'go' });
  if (p.demo) go.append(el('a', { href: p.demo }, 'Open it'));
  if (p.code) go.append(el('a', { href: p.code }, 'Read the code'));
  return el('article', { className: 'project' },
    el('h3', {}, p.title),
    el('p', {}, p.summary),
    el('p', { className: 'meta' }, `${p.year}. ${p.stack.join(', ')}.`),
    go);
}));

document.getElementById('focus').append(...CONTENT.focus.map(([term, text]) =>
  el('div', {}, el('dt', {}, term), el('dd', {}, text))));

function media(w) {
  if (w.youtube) return el('iframe', {
    src: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(w.youtube)}`,
    title: w.title, loading: 'lazy', allowFullscreen: true
  });
  if (w.video) return el('video', { src: w.video, poster: w.poster || '', controls: true, preload: w.poster ? 'none' : 'metadata', playsInline: true });
  return el('img', { loading: 'lazy', src: w.image, alt: w.alt || w.title });
}
document.getElementById('work').append(CONTENT.work.length
  ? el('div', { className: 'gallery' }, ...CONTENT.work.map(w =>
      el('figure', {}, media(w),
        el('figcaption', {}, el('strong', {}, w.title), ` ${[w.year, w.note].filter(Boolean).join('. ')}`))))
  : el('p', { className: 'empty' }, 'Videos and graphics are on their way here.'));

/* ---------- The bar ---------- */
let side;
function show(next) {
  side = next;
  root.classList.toggle('studio', side === 'studio');
  for (const [name, node] of Object.entries(sides)) node.inert = name !== side;
  buttons.forEach(b => b.setAttribute('aria-pressed', b.dataset.side === side));
  document.dispatchEvent(new CustomEvent('sidechange', { detail: side }));
}
function go(next) {
  if (next !== side) history.replaceState(null, '', next === 'studio' ? '#studio' : location.pathname + location.search);
  show(next);
}

let drag = null, suppressClick = false;
bar.addEventListener('pointerdown', e => {
  if (e.button) return;
  suppressClick = false;
  drag = { id: e.pointerId, x: e.clientX, from: side === 'studio' ? 1 : 0, p: null };
});
addEventListener('pointermove', e => {
  if (!drag || e.pointerId !== drag.id) return;
  const dx = e.clientX - drag.x;
  if (drag.p === null) {
    if (Math.abs(dx) < 6) return;
    bar.setPointerCapture(e.pointerId);
    root.classList.add('dragging');
  }
  drag.p = Math.min(1, Math.max(0, drag.from + dx / (innerWidth - bar.offsetWidth)));
  root.style.setProperty('--p', drag.p);
});
function endDrag(e) {
  if (!drag || e.pointerId !== drag.id) return;
  const { p, from } = drag;
  drag = null;
  if (p === null) return;
  suppressClick = true; // swallow only the click this drag may produce
  setTimeout(() => { suppressClick = false; });
  root.classList.remove('dragging');
  root.offsetWidth; // apply the transition before letting go, so the bar glides home
  root.style.removeProperty('--p');
  // A fifth of the way across is enough to commit to the other side.
  const crossed = Math.abs(p - from) > .2;
  go(crossed ? (from ? 'engineering' : 'studio') : side);
}
addEventListener('pointerup', endDrag);
addEventListener('pointercancel', endDrag);

bar.addEventListener('click', e => {
  if (suppressClick) { suppressClick = false; return; }
  const button = e.target.closest('button');
  if (button) go(button.dataset.side);
});
addEventListener('hashchange', () => show(location.hash === '#studio' ? 'studio' : 'engineering'));

show(location.hash === '#studio' ? 'studio' : 'engineering');
requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('still')));
