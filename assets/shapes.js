/* The small geometric marks used in headings, cards and buttons. */
const SHAPES = (() => {
  const star = (n, outer, inner) => 'M' + Array.from({ length: n * 2 }, (_, i) => {
    const a = i * Math.PI / n - Math.PI / 2, r = i % 2 ? inner : outer;
    return `${(20 + r * Math.cos(a)).toFixed(2)} ${(20 + r * Math.sin(a)).toFixed(2)}`;
  }).join('L') + 'Z';
  const dot = (x, y, r) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${r * 2} 0a${r} ${r} 0 1 0 ${-r * 2} 0Z`;
  return {
    ring: 'M1 1H39V39H1Z' + dot(20, 20, 13),
    burst: star(14, 20, 13.5),
    flower: [[12, 12], [28, 12], [12, 28], [28, 28]].map(([x, y]) => dot(x, y, 11)).join('') + 'M12 12V28H28V12Z',
    cross: 'M13 1H27Q24 9 25 15Q31 16 39 13V27Q31 24 25 25Q24 31 27 39H13Q16 31 15 25Q9 24 1 27V13Q9 16 15 15Q16 9 13 1Z',
    pinwheel: 'M1 1H20V20ZM39 1V20H20ZM39 39H20V20ZM1 39V20H20Z',
    dots: [7, 20, 33].flatMap(x => [7, 20, 33].map(y => dot(x, y, 6.4))).join(''),
    spark: 'M20 0Q22 18 40 20Q22 22 20 40Q18 22 0 20Q18 18 20 0Z',
    quarters: 'M18.5 1V18.5H1A17.5 17.5 0 0 1 18.5 1ZM21.5 1A17.5 17.5 0 0 1 39 18.5H21.5ZM39 21.5A17.5 17.5 0 0 1 21.5 39V21.5ZM18.5 39A17.5 17.5 0 0 1 1 21.5H18.5Z',
    petals: 'M1 7H13V20A13 13 0 0 1 1 33ZM14 7H26V20A13 13 0 0 1 14 33ZM27 7H39V20A13 13 0 0 1 27 33Z'
  };
})();
function shape(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg'), path = document.createElementNS(ns, 'path');
  svg.setAttribute('viewBox', '0 0 40 40');
  svg.setAttribute('class', 'shape');
  svg.setAttribute('aria-hidden', 'true');
  path.setAttribute('d', SHAPES[name] || SHAPES.spark);
  if (name === 'ring') path.setAttribute('fill-rule', 'evenodd');
  svg.append(path);
  return svg;
}
