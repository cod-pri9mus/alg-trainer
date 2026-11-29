import {locale, sliceCount, t} from './i18n.js';
import {timeText} from './timer.js';

export function node(tag, text, className) {
  const result = document.createElement(tag);
  if (text != null) result.textContent = text;
  if (className) result.className = className;
  return result;
}

export function metrics(target, stats, full = false) {
  const entries = [['Count','count'], [t('Последнее'),'last'], ['Best','best'], ['Mean','mean'], ['Ao5','ao5'], ['Ao12','ao12']];
  if (full) entries.push(['Worst','worst'], ['Best Ao5','best_ao5'], ['Best Ao12','best_ao12']);
  target.replaceChildren(...entries.map(([label, key]) => {
    const box = node('div', null, 'metric');
    box.append(node('span', label), node('strong', key === 'count' ? stats.count : timeText(stats[key])));
    return box;
  }));
}

const percent = value => value == null ? '—' : (value > 0 ? '+' : '') + (value * 100).toFixed(0) + '%';

export function renderTable(body, rows, query, sort) {
  const ordering = {
    slow: (a,b) => (b.relative ?? -1) - (a.relative ?? -1) || (b.mean ?? -1) - (a.mean ?? -1),
    new: (a,b) => a.count - b.count,
    old: (a,b) => (a.date ?? '0').localeCompare(b.date ?? '0'),
    improved: (a,b) => (a.trend ?? Infinity) - (b.trend ?? Infinity),
    name: () => 0,
  };
  const relevant = rows.filter(row => row.name.toLowerCase().includes(query.toLowerCase()));
  relevant.sort((a,b) => ordering[sort](a,b) || a.name.localeCompare(b.name));
  body.replaceChildren();
  for (const row of relevant) {
    const tableRow = node('tr', null, row.count ? '' : 'muted');
    for (const text of [row.name, row.min_slices ?? '—', row.count, timeText(row.best), timeText(row.mean),
      timeText(row.mean5) + ' / ' + timeText(row.mean12), timeText(row.ao5) + ' / ' + timeText(row.ao12),
      percent(row.trend), percent(row.relative == null ? null : row.relative - 1),
      row.date ? new Date(row.date).toLocaleDateString(locale) : t('Не изучалась')]) {
      tableRow.append(node('td', text));
    }
    body.append(tableRow);
  }
}

export function renderCategories(target, categories) {
  const max = Math.max(1, ...categories.map(group => group.mean ?? 0));
  target.replaceChildren();
  for (const item of categories) {
    const row = node('div', null, 'bucket');
    const bar = node('meter');
    bar.max = max;
    bar.value = item.mean ?? 0;
    bar.setAttribute('aria-label', t('Среднее, мс'));
    row.append(node('span', sliceCount(item.min_slices)), bar, node('span', [
      timeText(item.mean) + ' ' + t('ср.'), timeText(item.best) + ' ' + t('рек.'),
      item.count + ' ' + t('поп.'), item.studied + '/' + item.total + ' ' + t('изуч.'),
      percent(item.trend),
    ].join(' · ')));
    target.append(row);
  }
}

export function renderLine(canvas, hint, points, graph, open) {
  const {width, height} = canvas.getBoundingClientRect();
  if (!width || !height) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext('2d');
  ctx.scale(scale, scale);
  ctx.font = '13px system-ui';
  const message = t('Наведите на точку или нажмите для подробностей.');
  hint.textContent = points.length ? message : t('За выбранный период нет попыток.');
  canvas.onmousemove = canvas.onclick = canvas.onmouseleave = null;
  if (!points.length) return;
  const left = 62;
  const bottom = height - 28;
  const max = points.reduce((largest, p) => Math.max(largest, p.ms), 1000);
  const usable = width - left - 20;
  const x = i => points.length === 1 ? left + usable / 2 : left + i * usable / (points.length - 1);
  const y = value => bottom - (bottom - 17) * value / max;
  for (let i = 0; i <= 4; i++) {
    const value = max * i / 4;
    ctx.strokeStyle = '#313640';
    ctx.beginPath(); ctx.moveTo(left, y(value)); ctx.lineTo(width - 10, y(value)); ctx.stroke();
    ctx.fillStyle = '#b9bfcc';
    ctx.fillText(timeText(value), 6, y(value) + 4);
  }
  for (const [key, color] of [['ms','#f3d06c'], ['mean','#86d6b7'], ['ao5','#8fafff'], ['ao12','#f2a9cf']]) {
    if (key !== 'ms' && !graph[key]) continue;
    ctx.strokeStyle = ctx.fillStyle = color;
    ctx.lineWidth = 1.7;
    ctx.beginPath();
    let previous = false;
    points.forEach((p, i) => {
      if (p[key] == null) {previous = false; return;}
      if (previous) ctx.lineTo(x(i), y(p[key]));
      else ctx.moveTo(x(i), y(p[key]));
      previous = true;
    });
    ctx.stroke();
    if (points.length <= 190) points.forEach((p, i) => {
      if (p[key] == null) return;
      ctx.beginPath(); ctx.arc(x(i), y(p[key]), key === 'ms' ? 3 : 2, 0, Math.PI * 2); ctx.fill();
    });
  }
  function pointAt(event) {
    const index = points.length === 1 ? 0 : Math.round((event.offsetX - left) * (points.length - 1) / usable);
    return points[Math.max(0, Math.min(points.length - 1, index))];
  }
  canvas.onmousemove = event => {
    const p = pointAt(event);
    hint.textContent = new Date(p.date).toLocaleString(locale) + ' · ' + timeText(p.ms) +
      ' · ' + t('Среднее 5') + ' ' + timeText(p.mean) + ' · Ao5 ' + timeText(p.ao5) + ' · Ao12 ' + timeText(p.ao12);
  };
  canvas.onmouseleave = () => {hint.textContent = message;};
  canvas.onclick = event => open(pointAt(event).id);
}
