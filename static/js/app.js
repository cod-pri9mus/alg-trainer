import {locale, sessionName, sliceCount, t} from './i18n.js';
import {api, pendingKey} from './api.js';
import {renderCases} from './cases.js';
import {metrics, node, renderCategories, renderLine, renderTable} from './statistics.js';
import {makeTimer, timeText} from './timer.js';
import {colorFaces, drawShape, oppositeFace} from './visualization.js';

const byId = id => document.getElementById(id);
const state = {settings:null, sessions:[], cases:[], attempts:[], stats:{count:0}, current:null,
  owner:false, pending:null, posting:false, busy:false, warnings:[], statistics:null};
let mutations = Promise.resolve();

function announce(message = '') {
  if (state.stopped) return;
  const warnings = state.warnings.map(warning => warning.replace(/: (.+)$/, (_, detail) => ': ' + t(detail)));
  const text = [...warnings, message].filter(Boolean).join('\n');
  byId('notice').textContent = text;
  byId('notice').hidden = !text;
}

function moves(target, sequence) {
  target.replaceChildren(...(sequence || '').split(' ').filter(Boolean).map(move => node('span', move)));
}

function options(target, rows, selected) {
  target.replaceChildren(...rows.map(([id, label]) => {
    const option = node('option', label);
    option.value = id;
    return option;
  }));
  target.value = selected;
  if (target.selectedIndex < 0) target.selectedIndex = 0;
}

function renderSelection() {
  const search = byId('search').value.trim().toLowerCase();
  const count = renderCases(byId('groups'), state.cases, state.settings, search,
    (ids, checked) => saveSettings(current => {
      const pool = new Set(current.selected ?? state.cases.map(c => c.id));
      ids.forEach(id => checked ? pool.add(id) : pool.delete(id));
      return {selected:[...pool]};
    }, true),
    depth => saveSettings(current => ({expanded: current.expanded.includes(depth)
      ? current.expanded.filter(d => d !== depth) : [...current.expanded, depth]})));
  byId('selectedCount').textContent = count + ' / ' + state.cases.length;
}

function renderSettings() {
  const settings = state.settings;
  byId('mode').value = settings.mode;
  if (byId('finalTurn')) byId('finalTurn').checked = settings.final_turn;
  if (byId('cubeSlot')) byId('cubeSlot').value = settings.cube_slot;
  if (byId('cubeUp')) {
    const [up, front] = settings.cube_palette;
    const rows = colorFaces.map(([value,label]) => [value,t(label)]);
    options(byId('cubeUp'), rows, up);
    options(byId('cubeFront'), rows.filter(([value]) => value !== up && value !== oppositeFace[up]), front);
  }
  options(byId('session'), state.sessions.map(s => [s.id, sessionName(s)]), settings.active_session);
  byId('holdTime').value = settings.hold_ms;
  document.querySelectorAll('[data-visible]').forEach(box => {
    box.checked = !settings.hidden.includes(box.dataset.visible);
  });
  document.querySelectorAll('[data-panel]').forEach(box => {
    const panel = box.dataset.panel;
    box.checked = settings.panels[panel];
    byId('layout').classList.toggle('no-' + panel, !box.checked);
    byId(panel === 'cases' ? 'casePanel' : 'historyPanel').hidden = !box.checked;
  });
}

function renderTask() {
  const task = state.current;
  const hidden = new Set(state.settings.hidden);
  byId('tabBlock').hidden = state.owner;
  byId('task').hidden = !task;
  byId('empty').hidden = Boolean(task);
  byId('emptyHint').textContent = !state.owner ? t('Перенесите тренировку в эту вкладку.')
    : state.cases.length ? t('Выберите один или несколько случаев слева.')
    : t('Импортируйте базу через parser.py и перезапустите сервер.');
  byId('caseName').textContent = task && !hidden.has('name') ? task.name : '';
  byId('difficulty').hidden = !task || hidden.has('slices');
  byId('difficulty').textContent = !task || hidden.has('slices') ? '' : sliceCount(task.min_slices);
  if (!task) return;
  moves(byId('scramble'), task.scramble);
  const showSolution = !hidden.has('solution');
  const showShape = !hidden.has('shape');
  moves(byId('algorithm'), showSolution ? task.solution : '');
  byId('copySolution').hidden = !showSolution;
  byId('showSolution').checked = showSolution;
  byId('shape').hidden = !showShape;
  drawShape(byId('shape'), showShape ? task.shape : null, state.settings.cube_palette);
  byId('progress').textContent = task.mode === 'shuffle' ?
    t('Цикл') + ' · ' + task.progress + ' / ' + task.pool_count : t('Выбрано') + ' · ' + task.pool_count;
  byId('cycle').hidden = task.mode !== 'shuffle';
  byId('cycle').max = task.pool_count;
  byId('cycle').value = task.progress;
}

function showAttempt(attempt) {
  const details = byId('attemptDetails');
  const shape = node('div', null, 'shape');
  drawShape(shape, attempt.shape, state.settings.cube_palette);
  const scramble = node('div', null, 'moves');
  const solution = node('div', null, 'moves');
  moves(scramble, attempt.scramble);
  moves(solution, attempt.solution);
  const remove = node('button', t('Удалить попытку'), 'danger');
  remove.disabled = !state.owner || timer.state !== 'IDLE';
  remove.onclick = () => {
    if (!confirm(t('Удалить эту попытку?'))) return;
    action(async () => {
      Object.assign(state, await api('/api/attempts/' + encodeURIComponent(attempt.id), 'DELETE'));
      byId('attemptDialog').close();
      renderHistory();
      if (byId('statsDialog').open) await loadStatistics();
    });
  };
  details.replaceChildren(node('h3', timeText(attempt.ms) + ' · ' + (attempt.name || attempt.case_id)),
    node('p', new Date(attempt.date).toLocaleString(locale) + ' · ' +
      (attempt.min_slices == null ? '—' : sliceCount(attempt.min_slices)), 'muted'),
    shape, node('h3', t('Скрамбл')), scramble, node('h3', t('Решение')), solution, remove);
  byId('attemptDialog').showModal();
}

function renderHistory() {
  metrics(byId('quickStats'), state.stats);
  const list = byId('history');
  list.replaceChildren();
  if (!state.attempts.length) list.append(node('p', t('В этой сессии пока нет попыток.'), 'muted'));
  for (const attempt of state.attempts) {
    const row = node('button', null, 'historyRow');
    row.append(node('strong', timeText(attempt.ms)), node('span', attempt.name || attempt.case_id),
      node('small', attempt.min_slices ?? '—'));
    row.onclick = () => showAttempt(attempt);
    list.append(row);
  }
}

function renderTimer(status, value) {
  const changed = byId('timer').dataset.state !== status;
  byId('timer').dataset.state = status;
  byId('timer').textContent = timeText(value);
  const hints = {IDLE:t('Удерживайте Space для старта'), HOLDING:t('Удерживайте Space'), READY:t('Отпустите Space'),
    RUNNING:t('Нажмите клавишу для остановки · Esc для отмены'), FINISHING:t('Сохранение попытки')};
  const hint = status === 'FINISHING' && state.pending && !state.posting ?
    t('Повторите запись или отмените результат клавишей Esc') : hints[status];
  if (byId('timerHelp').textContent !== hint) byId('timerHelp').textContent = hint;
  if (changed || status === 'FINISHING') refreshButtons();
}

function refreshButtons() {
  if (state.stopped) return;
  const locked = timer.state !== 'IDLE';
  const trainerStage = byId('trainerStage');
  if (trainerStage) trainerStage.disabled = locked || state.busy;
  const discipline = byId('trainerDiscipline');
  if (discipline) discipline.disabled = locked || state.busy;
  for (const id of ['cubeUp','cubeFront','cubeSlot']) {
    if (byId(id)) byId(id).disabled = locked || state.busy || !state.owner;
  }
  const reference = byId('oblReference');
  if (reference) reference.disabled = locked;
  const languageSelect = byId('language');
  if (languageSelect) languageSelect.disabled = locked || state.busy;
  byId('next').disabled = locked || !state.owner || state.busy;
  byId('retry').hidden = !state.pending || state.posting;
  for (const id of ['openStats','openSettings','manageSessions','shutdown','session']) {
    byId(id).disabled = locked || state.busy || !state.owner;
  }
  byId('mode').disabled = !state.owner;
  if (byId('finalTurn')) byId('finalTurn').disabled = !state.owner;
  byId('showSolution').disabled = !state.owner;
  for (const id of ['selectAll','clearPool']) byId(id).disabled = !state.owner;
}

const timer = makeTimer({
  canStart: () => state.owner && !state.pending && !state.busy && Boolean(state.current),
  getHold: () => state.settings.hold_ms,
  capture: () => state.current,
  onState: renderTimer,
  onCancel(status) {
    if (status === 'FINISHING' && state.posting) return false;
    state.pending = null;
    sessionStorage.removeItem(pendingKey);
    announce();
    requestAnimationFrame(async () => {
      if (timer.state !== 'IDLE' || !state.owner) return;
      try { await fetchTask('next', {refresh:true}); } catch (error) { announce(error.message); }
    });
    return true;
  },
  onFinish(task, milliseconds) {
    state.pending = {id:crypto.randomUUID(), task:task.id, ms:milliseconds};
    sessionStorage.setItem(pendingKey, JSON.stringify(state.pending));
    mutations.then(submit);
  },
});

async function fetchTask(actionName, payload) {
  const response = await api('/api/training/' + actionName, 'POST', payload);
  state.current = response.current;
  renderTask();
}

function action(callback) {
  const run = async () => {
    state.busy = true;
    refreshButtons();
    try {
      await callback();
      if (!state.pending) announce();
    } catch (error) {
      announce(error.message);
      if (error.code === 'tab_conflict') {
        state.owner = false;
        renderTask();
      }
    } finally {
      state.busy = false;
      refreshButtons();
    }
  };
  mutations = mutations.then(run);
  return mutations;
}

function saveSettings(getChanges, refreshTask = false) {
  return action(async () => {
    if (!state.owner) return;
    state.settings = await api('/api/settings', 'PUT', getChanges(state.settings));
    renderSelection();
    renderSettings();
    if (refreshTask && timer.state === 'IDLE') await fetchTask('next', {refresh:true});
    else renderTask();
    if (refreshTask && timer.state === 'IDLE') {
      Object.assign(state, await api('/api/attempts'));
      renderHistory();
    }
  });
}

async function submit() {
  if (!state.pending || state.posting || !state.owner) return;
  state.posting = true;
  renderTimer('FINISHING', state.pending.ms);
  try {
    Object.assign(state, await api('/api/attempts', 'POST', state.pending));
    state.pending = null;
    sessionStorage.removeItem(pendingKey);
    renderTask();
    renderHistory();
    timer.idle();
    announce();
  } catch (error) {
    announce(error.message + ' ' + t('Результат оставлен для повторной записи.'));
  } finally {
    state.posting = false;
    if (state.pending) renderTimer('FINISHING', state.pending.ms);
    refreshButtons();
  }
}

function graphForm() {
  const graph = state.settings.graph;
  options(byId('filterSession'), [['current',t('Текущая')], ['all',t('Все')], ...state.sessions.map(s => [s.id, sessionName(s)])], graph.session);
  options(byId('filterCase'), [['',t('Все ситуации')], ...state.cases.map(c => [c.id, c.name])], graph.case);
  const depths = [...new Set(state.cases.map(item => item.min_slices))].sort((a,b) => a-b);
  options(byId('filterSlices'), [[0,t('Все категории')], ...depths.map(depth => [depth,String(depth)])], graph.slices);
  byId('filterDays').value = graph.days;
  document.querySelectorAll('[data-series]').forEach(box => {
    box.checked = Boolean(graph[box.dataset.series]);
  });
}

function renderGraph() {
  if (!state.statistics || !byId('statsDialog').open) return;
  renderLine(byId('lineChart'), byId('chartHint'), state.statistics.series, state.settings.graph, id => {
    const attempt = state.statistics.attempts.find(item => item.id === id);
    if (attempt) showAttempt(attempt);
  });
}
function renderStatsTable() {
  if (!state.statistics) return;
  renderTable(byId('caseStats').tBodies[0], state.statistics.cases, byId('statsSearch').value,
    byId('statsSort').value);
}
async function loadStatistics() {
  const params = new URLSearchParams({session:byId('filterSession').value, days:byId('filterDays').value,
    case:byId('filterCase').value, slices:byId('filterSlices').value});
  state.statistics = await api('/api/statistics?' + params);
  metrics(byId('fullStats'), state.statistics.summary, true);
  renderCategories(byId('categoryChart'), state.statistics.categories);
  renderGraph();
  renderStatsTable();
}

async function claim(takeover = false) {
  try {
    await api('/api/training/claim', 'POST', {takeover});
    state.owner = true;
    await fetchTask('next', {});
    const saved = sessionStorage.getItem(pendingKey);
    if (saved) {
      state.pending = JSON.parse(saved);
      timer.finishing(state.pending.ms);
      await submit();
    }
  } catch (error) {
    if (error.status !== 409) throw error;
    state.owner = false;
    state.current = null;
    announce(error.message);
  }
  renderTask();
  refreshButtons();
}

function bind() {
  for (const id of ['trainerDiscipline', 'trainerStage']) {
    byId(id)?.addEventListener('change', event => {
      if (timer.state === 'IDLE' && !state.busy) location.assign(event.target.value);
    });
  }
  byId('cubeSlot')?.addEventListener('change', event => {
    const cube_slot = event.target.value;
    event.target.blur();
    saveSettings(() => ({cube_slot}), true);
  });
  byId('cubeUp')?.addEventListener('change', event => {
    const up = event.target.value;
    event.target.blur();
    saveSettings(current => {
      const prior = current.cube_palette[1];
      const front = [prior, ...colorFaces.map(([face]) => face)]
        .find(face => face !== up && face !== oppositeFace[up]);
      return {cube_palette: [up, front]};
    });
  });
  byId('cubeFront')?.addEventListener('change', event => {
    const front = event.target.value;
    event.target.blur();
    saveSettings(current => ({cube_palette: [current.cube_palette[0], front]}));
  });
  byId('oblReference')?.addEventListener('click', () => {
    if (timer.state !== 'IDLE') return;
    drawShape(byId('oblSolvedShape'), state.catalog.solved_shape);
    byId('oblReferenceDialog').showModal();
  });
  byId('language')?.addEventListener('change', event => {
    const language = event.target.value;
    action(async () => {
      if (state.owner) await api('/api/training/release', 'POST');
      document.cookie = 'sq1_language=' + language + '; Path=/; SameSite=Strict; Max-Age=31536000';
      location.reload();
    });
  });
  document.querySelectorAll('[data-close]').forEach(button => {
    button.onclick = () => button.closest('dialog').close();
  });
  byId('takeover').onclick = () => action(() => claim(true));
  byId('search').oninput = renderSelection;
  byId('selectAll').onclick = () => saveSettings(() => ({selected:null}), true);
  byId('clearPool').onclick = () => saveSettings(() => ({selected:[]}), true);
  byId('mode').onchange = event => {
    const mode = event.target.value;
    saveSettings(() => ({mode}), true);
    event.target.blur();
  };
  byId('session').onchange = event => {
    const active_session = event.target.value;
    saveSettings(() => ({active_session}), true);
    event.target.blur();
  };
  byId('next').onclick = event => {
    if (timer.state !== 'IDLE') return;
    event.target.blur();
    action(() => fetchTask('skip', {task:state.current?.id}));
  };
  byId('retry').onclick = submit;
  for (const [id, key] of [['copyScramble','scramble'], ['copySolution','solution']]) {
    byId(id).onclick = event => {
      event.target.blur();
      navigator.clipboard.writeText(state.current[key]).then(
        () => announce(t('Скопировано.')), () => announce(t('Не удалось скопировать.')));
    };
  }
  byId('showSolution').onchange = event => {
    const checked = event.target.checked;
    event.target.blur();
    saveSettings(current => ({hidden:checked ? current.hidden.filter(value => value !== 'solution')
      : [...current.hidden, 'solution']}));
  };
  byId('finalTurn')?.addEventListener('change', event => {
    const final_turn = event.target.checked;
    event.target.blur();
    saveSettings(() => ({final_turn}));
  });
  byId('openSettings').onclick = () => byId('settingsDialog').showModal();
  byId('holdTime').onchange = event => {
    const hold_ms = Number(event.target.value);
    if (event.target.reportValidity() && Number.isInteger(hold_ms) && hold_ms >= 100) {
      saveSettings(() => ({hold_ms}));
    }
  };
  document.querySelectorAll('[data-visible]').forEach(box => {
    box.onchange = () => {
      const {visible} = box.dataset;
      const checked = box.checked;
      saveSettings(current => ({hidden:checked ? current.hidden.filter(item => item !== visible)
        : [...current.hidden, visible]}));
    };
  });
  document.querySelectorAll('[data-panel]').forEach(box => {
    box.onchange = () => {
      const checked = box.checked;
      saveSettings(current => ({panels:{...current.panels, [box.dataset.panel]:checked}}));
    };
  });
  byId('manageSessions').onclick = () => {
    byId('sessionName').value = sessionName(state.sessions.find(s => s.id === state.settings.active_session));
    byId('sessionDialog').showModal();
  };
  for (const [button, method, suffix, confirmation] of [
    ['newSession','POST','',null], ['renameSession','PATCH','active',null],
    ['clearSession','DELETE','history',t('Очистить все попытки активной сессии?')],
    ['deleteSession','DELETE','active',t('Удалить активную сессию и все её попытки?')],
  ]) {
    byId(button).onclick = () => {
      if (confirmation && !confirm(confirmation)) return;
      const sid = encodeURIComponent(state.settings.active_session);
      const path = '/api/sessions' + (suffix ? '/' + sid : '') + (suffix === 'history' ? '/history' : '');
      action(async () => {
        Object.assign(state, await api(path, method, {name:byId('sessionName').value}));
        renderSettings();
        renderHistory();
        await fetchTask('next', {refresh:true});
        byId('sessionDialog').close();
      });
    };
  }
  byId('openStats').onclick = () => {
    graphForm();
    byId('statsDialog').showModal();
    action(loadStatistics);
  };
  const graphChange = () => {
    const graph = {session:byId('filterSession').value, days:Number(byId('filterDays').value),
      case:byId('filterCase').value, slices:Number(byId('filterSlices').value)};
    document.querySelectorAll('[data-series]').forEach(box => {graph[box.dataset.series] = box.checked;});
    action(async () => {
      state.settings = await api('/api/settings','PUT',{graph});
      await loadStatistics();
    });
  };
  for (const id of ['filterSession','filterDays','filterCase','filterSlices']) byId(id).onchange = graphChange;
  document.querySelectorAll('[data-series]').forEach(box => {box.onchange = graphChange;});
  byId('statsSearch').oninput = renderStatsTable;
  byId('statsSort').onchange = renderStatsTable;
  window.addEventListener('resize', renderGraph);
  byId('shutdown').onclick = () => {
    if (!confirm(t('Выключить сервер тренажёра?'))) return;
    action(async () => {
      await api('/shutdown', 'POST', {});
      const screen = node('div', null, 'notice');
      screen.append(node('h1',t('Сервер остановлен')), node('p',t('Вкладку можно закрыть.')));
      state.stopped = true;
      document.body.replaceChildren(screen);
    });
  };
}

async function initialize() {
  Object.assign(state, await api('/api/bootstrap'));
  const count = byId('catalogCount');
  if (count && Number.isInteger(state.catalog?.source_algorithms)) {
    count.textContent = t('SpeedCubeDB: {cards} карточек · {algs} алгоритма')
      .replace('SpeedCubeDB', state.catalog.label ?? 'SpeedCubeDB')
      .replace('{cards}', state.catalog.cards)
      .replace('{algs}', state.catalog.source_algorithms);
    count.hidden = false;
  } else if (count && state.catalog?.label && Number.isInteger(state.catalog.cards)) {
    count.textContent = t('{source}: {cards} карточек')
      .replace('{source}', state.catalog.label).replace('{cards}', state.catalog.cards);
    count.hidden = false;
  }
  bind();
  renderSettings();
  renderSelection();
  renderHistory();
  announce();
  await claim();
}
initialize().catch(error => announce(error.message));
