const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const stage = document.getElementById('stage');
const detail = document.getElementById('detail');
const SIDES = ['software', 'studio'];
const LABEL = { software: 'Software', studio: 'Graphics' };
const ICONS = Object.keys(SHAPES);
const CLAY = {
  software: [[.22, .52, .12], [1, .97, .9], [.84, .73, .54]],
  studio: [[.78, .97, .2], [.95, .94, .9], [.27, .28, .25]]
};

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) key in node ? node[key] = value : node.setAttribute(key, value);
  node.append(...children.filter(Boolean));
  return node;
}
const arrow = glyph => el('span', { className: 'arrow', 'aria-hidden': 'true' }, glyph);
// "{burst}" becomes a shape, "*word*" takes the accent colour.
const rich = text => text.split(/(\{\w+\}|\*[^*]+\*)/).filter(Boolean).map(part =>
  part[0] === '{' ? shape(part.slice(1, -1)) : part[0] === '*' ? el('em', {}, part.slice(1, -1)) : part);

/* ---------- Pages ---------- */
function card(item, i) {
  const src = item.thumb || item.image;
  const open = el('button', { type: 'button' }, item.title);
  const node = el('article', { className: 'card' },
    src && el('img', { className: 'thumb', src, alt: '', loading: 'lazy' }),
    el('div', { className: 'card-top' }, shape(ICONS[i % ICONS.length]), arrow('↗')),
    el('h3', {}, open),
    el('p', { className: 'kind' }, item.kind),
    el('p', { className: 'excerpt' }, item.sections[0][1]));
  open.addEventListener('click', () => showDetail(item, i));
  node.addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse' || reduced.matches) return;
    const r = node.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    node.style.transform = `perspective(900px) rotateX(${-y * 8}deg) rotateY(${x * 8}deg) translateY(-4px)`;
  });
  node.addEventListener('pointerleave', () => { node.style.transform = ''; });
  return node;
}

function page(side) {
  const c = CONTENT[side], p = text => el('p', {}, text);
  const title = text => el('h2', { className: 'title' }, text);
  return el('div', { className: 'page', id: side, hidden: true },
    el('canvas', { className: 'backdrop', 'aria-hidden': 'true' }),
    el('section', { className: 'hero wrap' },
      el('canvas', { className: 'sculpture', 'aria-hidden': 'true' }),
      el('div', { className: 'hero-text' },
        el('p', { className: 'who' }, el('strong', {}, 'Tawfique Hassan'), ' ', el('span', {}, c.role)),
        el('h1', { tabIndex: -1 }, ...c.headline.map(line => el('span', { className: 'line' }, ...rich(line), ' '))),
        el('p', { className: 'lead' }, c.intro),
        el('div', { className: 'actions' },
          el('a', { className: 'button solid', href: `#${side}-work` }, side === 'software' ? 'View projects' : 'View work', ' ', arrow('↓')),
          el('button', { type: 'button', className: 'button', 'data-switch': '' })))),
    el('section', { className: 'statement wrap ruled' }, el('p', {}, ...rich(c.statement))),
    el('section', { className: 'about wrap ruled', id: `${side}-about` },
      title('About'),
      el('div', { className: 'split' },
        el('div', { className: 'portrait' }, CONTENT.photo
          ? el('img', { src: CONTENT.photo, alt: 'Tawfique Hassan' })
          : el('span', { className: 'placeholder' }, shape('flower'), 'Photo')),
        el('div', { className: 'story' }, ...c.about.map(p),
          el('dl', { className: 'facts' }, ...c.facts.map(([term, main, sub]) =>
            el('div', {}, el('dt', {}, term), el('dd', {}, main), sub && el('dd', { className: 'sub' }, sub))))))),
    el('section', { className: 'work wrap ruled', id: `${side}-work` },
      title(c.workTitle), el('p', { className: 'intro' }, c.workIntro),
      el('div', { className: 'cards' }, ...c.work.map((item, i) => card(item, i)))),
    el('footer', { className: 'contact wrap ruled', id: `${side}-contact` },
      el('h2', {}, 'Let’s talk', el('em', {}, '.'), ' ', shape('spark')),
      el('p', { className: 'intro' }, LOREM[1]),
      el('div', { className: 'actions' }, ...Object.entries(CONTENT.links).filter(([, href]) => href).map(([label, href], i) =>
        el('a', { className: i ? 'button' : 'button solid', href, target: '_blank', rel: 'noopener' }, label, ' ', arrow('↗'))))));
}

function showDetail(item, i) {
  let media;
  if (item.youtube) media = el('iframe', { src: `https://www.youtube-nocookie.com/embed/${encodeURIComponent(item.youtube)}`, title: item.title, allowFullscreen: true });
  else if (item.video) media = el('video', { src: item.video, controls: true, playsInline: true, poster: item.thumb || '' });
  else if (item.image || item.thumb) media = el('img', { src: item.image || item.thumb, alt: item.title });
  else media = el('div', { className: 'blank' }, shape(ICONS[i % ICONS.length]));
  const close = el('button', { type: 'button', className: 'button' }, 'Close');
  close.addEventListener('click', () => detail.close());
  detail.replaceChildren(el('div', { className: 'sheet' }, media, el('div', { className: 'sheet-text' },
    el('h2', { id: 'detail-title' }, item.title),
    el('p', { className: 'kind' }, item.kind),
    ...item.sections.flatMap(([heading, text]) => [el('h3', {}, heading), el('p', {}, text)]),
    el('ul', { className: 'tags' }, ...item.tags.map(t => el('li', {}, t))),
    el('div', { className: 'actions' },
      item.demo && el('a', { className: 'button solid', href: item.demo }, 'Open it'),
      item.code && el('a', { className: 'button', href: item.code }, 'Read the code'), close))));
  detail.showModal();
  detail.scrollTop = 0;
}
detail.addEventListener('click', e => { if (e.target === detail) detail.close(); });
detail.addEventListener('close', () => detail.replaceChildren()); // stops any playing video

const pages = Object.fromEntries(SIDES.map(s => [s, page(s)]));
stage.append(...Object.values(pages));
const backdrops = Object.fromEntries(SIDES.map(s => [s, pages[s].querySelector('.backdrop')]));
const sculptures = Object.fromEntries(SIDES.map(s => [s, sculpture(pages[s].querySelector('.sculpture'), CLAY[s])]));
document.querySelectorAll('[data-link]').forEach(a => {
  const href = CONTENT.links[a.dataset.link];
  href ? a.href = href : a.remove();
});

/* ---------- Drawing ---------- */
let side, moving = false, time = 0, last = 0;
const aim = { x: 0, y: 0 }, target = { x: 0, y: 0 };
function paint(which = side) {
  const w = 160, h = Math.max(70, Math.min(340, Math.round(w * innerHeight / innerWidth)));
  drawFolds(backdrops[which], { w, h, seed: which === 'studio' ? 2.2 : .6, time: time * .07, scale: 3.1, side: which });
}
function sculpt(which = side) { sculptures[which]?.(time * .8, aim); }
function frame(now) {
  const dt = now - last;
  if (dt > 30 && !moving && !reduced.matches) {
    last = now;
    time += Math.min(100, dt) / 1000;
    aim.x += (target.x - aim.x) * .08;
    aim.y += (target.y - aim.y) * .08;
    paint();
    if (scrollY < innerHeight) sculpt();
  }
  requestAnimationFrame(frame);
}
addEventListener('pointermove', e => { target.x = e.clientX / innerWidth * 2 - 1; target.y = e.clientY / innerHeight * 2 - 1; });
addEventListener('resize', () => { paint(); sculpt(); });

/* ---------- Switching sides ---------- */
const scrolls = { software: 0, studio: 0 };

function label(current) {
  const other = current === 'software' ? 'studio' : 'software';
  document.body.dataset.side = current;
  document.title = current === 'software' ? 'Tawfique Hassan | Software and AI engineering' : 'Tawfique Hassan | Video and graphics';
  document.querySelector('meta[name="theme-color"]').content = current === 'software' ? '#f4eddf' : '#10110f';
  document.querySelectorAll('[data-switch]').forEach(b => {
    const text = el('span', {}, LABEL[other], el('span', { className: 'long' }, ' portfolio'));
    b.replaceChildren(...(other === 'studio' ? [text, arrow('→')] : [arrow('←'), text]));
    b.setAttribute('aria-label', LABEL[other] + ' portfolio');
  });
  document.querySelector('.name').href = '#' + current;
  document.querySelectorAll('[data-section]').forEach(a => {
    a.href = `#${current}-${a.dataset.section}`;
    if (a.dataset.section === 'work') a.textContent = CONTENT[current].workTitle;
  });
}

async function go(next) {
  if (moving || next === side) return;
  moving = true;
  const from = side, out = pages[from], into = pages[next], dir = next === 'studio' ? 1 : -1;
  const hadFocus = out.contains(document.activeElement);
  scrolls[from] = scrollY;
  // Pin the outgoing page and its backdrop where they are, so each side keeps its own scroll position.
  Object.assign(backdrops[from].style, { position: 'absolute', top: scrollY + 'px' });
  Object.assign(out.style, { position: 'fixed', top: -scrollY + 'px', left: 0, right: 0 });
  into.hidden = false;
  side = next;
  label(side);
  scrollTo({ top: scrolls[next], behavior: 'instant' });
  paint();
  sculpt();
  // With reduced motion on, a short drift and fade keeps the direction without the full sweep.
  const soft = reduced.matches, far = soft ? '72px' : '100vw';
  const timing = { duration: soft ? 450 : 850, easing: 'cubic-bezier(.7, 0, .15, 1)', fill: 'both' };
  const x = d => `translateX(calc(${d} * ${far}))`;
  const moves = [
    out.animate([{ transform: x(0) }, { transform: x(-dir) }], timing),
    into.animate([{ transform: x(dir), opacity: soft ? 0 : 1 }, { transform: x(0), opacity: 1 }], timing)
  ];
  await Promise.allSettled(moves.map(m => m.finished));
  out.hidden = true;
  out.removeAttribute('style');
  backdrops[from].removeAttribute('style');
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

side = fromHash();
pages[side].hidden = false;
label(side);
paint();
sculpt();
requestAnimationFrame(frame);
if (location.hash.includes('-')) document.querySelector(location.hash)?.scrollIntoView({ behavior: 'instant' });
