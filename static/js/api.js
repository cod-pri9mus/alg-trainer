import {t} from './i18n.js';

const token = document.querySelector('meta[name=local-token]').content;
const base = document.documentElement.dataset.apiBase || '';
export const pendingKey = 'sq1-pending' + base;
const tab = crypto.randomUUID();
window.addEventListener('pagehide', () => {
  fetch(base + '/api/training/release', {method:'POST', keepalive:true,
    headers:{'X-Local-Token':token, 'X-Training-Tab':tab}}).catch(() => {});
});

export async function api(path, method = 'GET', body) {
  const response = await fetch(base + path, {
    method,
    headers: {'X-Local-Token': token, 'X-Training-Tab': tab, 'Content-Type': 'application/json'},
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store',
  }).catch(() => {throw new Error(t('Не удалось подключиться к серверу.'));});
  const result = await response.json().catch(() => {throw new Error(t('Сервер вернул ошибку'));});
  if (!response.ok) {
    const error = new Error(result.error || t('Сервер вернул ошибку'));
    error.status = response.status;
    error.code = result.code;
    throw error;
  }
  return result;
}
