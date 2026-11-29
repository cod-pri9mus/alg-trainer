export function timeText(ms) {
  if (ms == null) return '—';
  const cs = Math.floor(ms / 10);
  const seconds = Math.floor(cs / 100);
  const fraction = String(cs % 100).padStart(2, '0');
  if (seconds < 60) return seconds + '.' + fraction;
  return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0') + '.' + fraction;
}

export function makeTimer({canStart, getHold, capture, onFinish, onCancel, onState}) {
  let state = 'IDLE';
  let started = 0;
  let snapshot = null;
  let heldAt = 0;
  let holdTask = 0;
  let frame = 0;
  let displayed = 0;

  function paint(next = state) {
    state = next;
    onState(state, displayed);
  }
  function tick() {
    if (state !== 'RUNNING') return;
    displayed = performance.now() - started;
    paint();
    frame = requestAnimationFrame(tick);
  }
  function idle(clear = false) {
    clearTimeout(holdTask);
    cancelAnimationFrame(frame);
    if (clear) displayed = 0;
    paint('IDLE');
  }
  function editable(target) {
    return target instanceof HTMLElement && (
      target.isContentEditable || target.closest('input, textarea, select, dialog')
    );
  }
  window.addEventListener('keydown', event => {
    if (event.repeat || event.isComposing || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key === 'Escape') {
      if (state !== 'IDLE') {
        event.preventDefault();
        if (onCancel(state) !== false) idle(true);
      } else if (!editable(event.target) && !document.querySelector('dialog[open]')) {
        idle(true);
      }
      return;
    }
    if (editable(event.target) || document.querySelector('dialog[open]')) return;
    if (state === 'RUNNING') {
      if (event.key.length !== 1 && !['Enter','Backspace','Tab','Delete','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(event.key)) return;
      event.preventDefault();
      displayed = Math.floor(performance.now() - started);
      cancelAnimationFrame(frame);
      paint('FINISHING');
      onFinish(snapshot, displayed);
      return;
    }
    if (event.code !== 'Space') return;
    event.preventDefault();
    if (state !== 'IDLE' || !canStart()) return;
    heldAt = performance.now();
    paint('HOLDING');
    holdTask = setTimeout(() => {
      if (state === 'HOLDING') paint('READY');
    }, getHold());
  });
  window.addEventListener('keyup', event => {
    if (event.code !== 'Space' || !['READY','HOLDING'].includes(state)) return;
    event.preventDefault();
    clearTimeout(holdTask);
    if (performance.now() - heldAt < getHold() || !canStart()) {
      idle();
      return;
    }
    snapshot = capture();
    displayed = 0;
    started = performance.now();
    paint('RUNNING');
    frame = requestAnimationFrame(tick);
  });
  window.addEventListener('blur', () => {
    if (['READY','HOLDING'].includes(state)) idle();
  });
  return {idle, finishing: ms => {displayed = ms; paint('FINISHING');}, get state() {return state;}};
}
