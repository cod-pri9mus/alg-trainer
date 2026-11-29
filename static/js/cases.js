import {sliceCount, t} from './i18n.js';

const ollLabels = new Map([
  ['oll-dot','Точки'], ['oll-angle','Угол'], ['oll-line','Палка'], ['oll-cross','Крест'],
]);
const ollOrder = [...ollLabels.keys()];

export function renderCases(target, cases, settings, search, select, expand) {
  const previousScroll = target.scrollTop;
  target.replaceChildren();
  const selected = new Set(settings.selected ?? cases.map(c => c.id));
  const groupList = new Map();
  for (const item of cases) {
    const group = item.group ?? item.min_slices;
    if (!groupList.has(group)) groupList.set(group, []);
    groupList.get(group).push(item);
  }
  for (const [depth, group] of [...groupList].sort(([a], [b]) => {
    if (ollLabels.has(a) && ollLabels.has(b)) return ollOrder.indexOf(a) - ollOrder.indexOf(b);
    if (typeof a === 'number' && typeof b === 'number') return a - b;
    return String(a).localeCompare(String(b), undefined, {numeric:true});
  })) {
    const visible = group.filter(c => c.name.toLowerCase().includes(search));
    if (!visible.length) continue;
    const checked = group.filter(c => selected.has(c.id)).length;
    const container = document.createElement('div');
    container.className = 'group';
    const header = document.createElement('div');
    header.className = 'groupHead';
    const choice = document.createElement('label');
    const box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = checked === group.length;
    box.indeterminate = checked > 0 && checked < group.length;
    box.onchange = () => select(group.map(c => c.id), box.checked);
    const count = document.createElement('span');
    count.textContent = checked + ' / ' + group.length;
    const label = typeof depth === 'number' ? sliceCount(depth) : t(ollLabels.get(depth) ?? depth);
    choice.append(box, label, count);
    const toggle = document.createElement('button');
    const opened = Boolean(search) || settings.expanded.includes(depth);
    toggle.textContent = opened ? '−' : '+';
    toggle.setAttribute('aria-label', t('Раскрытие категории') + ' ' + (ollLabels.has(depth) ? label : depth));
    toggle.setAttribute('aria-expanded', opened);
    toggle.disabled = Boolean(search);
    toggle.onclick = () => expand(depth);
    header.append(choice, toggle);
    container.append(header);
    if (opened) {
      const body = document.createElement('div');
      body.className = 'groupBody';
      for (const item of visible) {
        const label = document.createElement('label');
        label.className = 'caseRow';
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.checked = selected.has(item.id);
        checkbox.onchange = () => select([item.id], checkbox.checked);
        label.append(checkbox, item.name);
        body.append(label);
      }
      container.append(body);
    }
    target.append(container);
  }
  target.scrollTop = previousScroll;
  return selected.size;
}
