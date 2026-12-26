/* Site ident: every frame is a pure function of time, so it can be scrubbed. */
(() => {
  const canvas = document.getElementById('ident');
  const ctx = canvas.getContext('2d');
  const play = document.getElementById('play');
  const scrub = document.getElementById('scrub');
  const clock = document.getElementById('clock');
  const LOOP = 8, W = 1280, H = 720, COLS = 8, ROWS = 4, S = 160, BAR = 72;
  const ink = '#12262b', mist = '#e6edef', hot = '#ff5b2e', blush = '#ffd8ca', char = '#210b04';
  const ease = x => { x = Math.min(1, Math.max(0, x)); return x < .5 ? 4 * x ** 3 : 1 - (2 - 2 * x) ** 3 / 2; };

  function draw(t) {
    const x = (ease((t - .8) / 2.4) - ease((t - 4.8) / 2.4)) * (W - BAR);

    // Right of the bar: lines of text, growing and shrinking.
    ctx.fillStyle = mist; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = ink;
    for (let i = 0; i < 12; i++) {
      const wobble = Math.sin(i * 2.4 + t / LOOP * Math.PI * 2);
      ctx.fillRect(BAR + 60 + (i * 5 % 4) * 60, 48 + i * 54, 420 + wobble * 190 + (i * 7 % 5) * 70, 20);
    }

    // Left of the bar: the same frame as quarter-turning discs.
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 0, x, H); ctx.clip();
    ctx.fillStyle = char; ctx.fillRect(0, 0, W, H);
    for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
      const turn = ease((t - 2 - (c + r) * .14) / 1.4) + (c * 3 + r) % 4;
      ctx.save();
      ctx.translate(c * S + S / 2, r * S + S / 2 + 40);
      ctx.rotate(turn * Math.PI / 2);
      ctx.fillStyle = (c + r * 3) % 5 ? hot : blush;
      ctx.beginPath(); ctx.moveTo(-S / 2, -S / 2); ctx.arc(-S / 2, -S / 2, S, 0, Math.PI / 2); ctx.fill();
      ctx.restore();
    }
    ctx.restore();

    ctx.fillStyle = '#000'; ctx.fillRect(x, 0, BAR, H);
    clock.value = t.toFixed(1) + ' s';
  }

  let t = 3.4, last = 0, frame = 0;
  let playing = !matchMedia('(prefers-reduced-motion: reduce)').matches;
  let visible = document.documentElement.classList.contains('studio');

  function tick(now) {
    t = (t + Math.min(.1, (now - last) / 1000)) % LOOP;
    last = now;
    scrub.value = t / LOOP * 1000;
    draw(t);
    frame = requestAnimationFrame(tick);
  }
  function update() {
    cancelAnimationFrame(frame);
    play.textContent = playing ? 'Pause' : 'Play';
    if (playing && visible) { last = performance.now(); frame = requestAnimationFrame(tick); }
  }
  play.addEventListener('click', () => { playing = !playing; update(); });
  scrub.addEventListener('input', () => { playing = false; update(); t = Math.min(LOOP - .001, scrub.value / 1000 * LOOP); draw(t); });
  document.addEventListener('sidechange', e => { visible = e.detail === 'studio'; update(); });
  scrub.value = t / LOOP * 1000;
  draw(t);
  update();
})();
