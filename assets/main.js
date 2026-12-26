const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const stage = document.getElementById('stage');
const detail = document.getElementById('detail');
const SIDES = ['software', 'studio'];
const LABEL = { software: 'Software portfolio', studio: 'Graphics portfolio' };

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) key in node ? node[key] = value : node.setAttribute(key, value);
  node.append(...children.filter(Boolean));
  return node;
}
const arrow = glyph => el('span', { className: 'arrow', 'aria-hidden': 'true' }, glyph);
const p = text => el('p', {}, text);

/* ---------- Pages ---------- */
function card(item) {
  const src = item.thumb || item.image;
  const open = el('button', { type: 'button' }, item.title);
  open.addEventListener('click', () => showDetail(item));
  return el('article', { className: 'card' },
    el('p', { className: 'label kind' }, item.kind),
    src && el('img', { className: 'thumb', src, alt: '', loading: 'lazy' }),
    el('h3', {}, open),
    ...item.sections.flatMap(([heading, text]) => [el('p', { className: 'label' }, heading), p(text)]),
    el('p', { className: 'more' }, 'View details ', arrow('→')));
}

function page(side) {
  const c = CONTENT[side];
  const heading = (label, title, ...rest) => el('div', { className: 'heading' },
    el('p', { className: 'label' }, label), el('h2', {}, title), ...rest);
  return el('div', { className: 'page', id: side, hidden: true },
    el('section', { className: 'hero wrap' },
      el('div', {},
        el('h1', { tabIndex: -1 }, 'Tawfique Hassan'),
        el('p', { className: 'label role' }, c.role),
        ...c.intro.map(p),
        el('div', { className: 'actions' },
          el('a', { className: 'button solid', href: `#${side}-work` }, side === 'software' ? 'See the projects' : 'See the work', arrow('→')),
          el('button', { type: 'button', className: 'button', 'data-switch': '' }))),
      el('aside', {},
        el('div', { className: 'portrait' }, CONTENT.photo
          ? el('img', { src: CONTENT.photo, alt: 'Tawfique Hassan' })
          : el('span', {}, 'Photo')),
        el('dl', { className: 'facts' }, ...c.facts.map(([term, main, sub]) =>
          el('div', {}, el('dt', { className: 'label' }, term), el('dd', {}, main), sub && el('dd', { className: 'sub' }, sub)))))),
    el('section', { className: 'section', id: `${side}-about` },
      el('div', { className: 'wrap split' }, heading('About', 'Lorem ipsum dolor sit amet'), el('div', {}, ...c.about.map(p)))),
    el('section', { className: 'section alt', id: `${side}-work` },
      el('div', { className: 'wrap' },
        heading(side === 'software' ? 'Selected work' : 'Video and graphics', c.workTitle, el('p', { className: 'intro' }, c.workIntro)),
        el('div', { className: 'cards' }, ...c.work.map(card)))),
    el('footer', { className: 'section', id: `${side}-contact` },
      el('div', { className: 'wrap split' }, heading('Contact', 'Get in touch'),
        el('div', {}, p(LOREM[1]), el('div', { className: 'actions' },
          ...Object.entries(CONTENT.links).filter(([, href]) => href).map(([label, href]) =>
            el('a', { className: 'button', href, target: '_blank', rel: 'noopener' }, label)))))));
}

function showDetail(item) {
  let media;
  if (item.youtube) media = el('iframe', { src: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(item.youtube)}`, title: item.title, allowFullscreen: true });
  else if (item.video) media = el('video', { src: item.video, controls: true, playsInline: true, poster: item.thumb || '' });
  else if (item.image || item.thumb) media = el('img', { src: item.image || item.thumb, alt: item.title });
  const close = el('button', { type: 'button', className: 'button' }, 'Close');
  close.addEventListener('click', () => detail.close());
  detail.replaceChildren(el('div', { className: 'sheet' }, media,
    el('p', { className: 'label kind' }, item.kind),
    el('h2', { id: 'detail-title' }, item.title),
    ...item.sections.flatMap(([heading, text]) => [el('p', { className: 'label' }, heading), p(text)]),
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
stage.replaceChildren(...Object.values(pages));
document.querySelectorAll('[data-link]').forEach(a => {
  const href = CONTENT.links[a.dataset.link];
  href ? a.href = href : a.remove();
});

/* ---------- Switching sides ---------- */
let side, moving = false;
const scrolls = { software: 0, studio: 0 };
const fromHash = () => location.hash.startsWith('#studio') ? 'studio' : 'software';

function label(current) {
  const other = current === 'software' ? 'studio' : 'software';
  document.title = current === 'software' ? 'Tawfique Hassan | Software and AI engineering' : 'Tawfique Hassan | Video and graphics';
  document.querySelectorAll('[data-switch]').forEach(b =>
    b.replaceChildren(...(other === 'studio' ? [LABEL[other], arrow('→')] : [arrow('←'), LABEL[other]])));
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
  Object.assign(out.style, { position: 'fixed', top: out.getBoundingClientRect().top + 'px', left: 0, right: 0 });
  into.hidden = false;
  side = next;
  label(side);
  scrollTo({ top: scrolls[next], behavior: 'instant' });
  // With reduced motion on, a short drift and fade keeps the direction without the full sweep.
  const soft = reduced.matches, far = soft ? '72px' : '100vw';
  const timing = { duration: soft ? 400 : 700, easing: 'cubic-bezier(.65, 0, .2, 1)', fill: 'both' };
  const x = d => `translateX(calc(${d} * ${far}))`;
  const moves = [
    out.animate([{ transform: x(0) }, { transform: x(-dir) }], timing),
    into.animate([{ transform: x(dir), opacity: soft ? 0 : 1 }, { transform: x(0), opacity: 1 }], timing)
  ];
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
addEventListener('popstate', () => go(fromHash()));

side = fromHash();
pages[side].hidden = false;
label(side);
if (location.hash.includes('-')) document.querySelector(location.hash)?.scrollIntoView({ behavior: 'instant' });
