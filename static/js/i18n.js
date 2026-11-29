const root = document.documentElement;
const messages = JSON.parse(root.dataset.messages ?? '{}');
export const locale = root.lang || 'ru';
export const t = text => messages[text] ?? text;

export function sessionName(session) {
  return session.id === 'default' && session.name === 'Основная' ? t(session.name) : session.name;
}

export function sliceCount(depth) {
  if (root.dataset.cube) {
    return depth + ' ' + t(depth === 1 ? 'ход' : depth <= 4 ? 'хода' : 'ходов');
  }
  return depth + ' ' + t(depth === 1 ? 'слайс' : depth <= 4 ? 'слайса' : 'слайсов');
}
