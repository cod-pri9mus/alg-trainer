import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir, mkdtemp, readFile, rm} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {createInterface} from 'node:readline';
import {setTimeout as delay} from 'node:timers/promises';

const require = createRequire(import.meta.url);
const {chromium} = require('playwright');
await mkdir(resolve('.pytest_cache'), {recursive:true});
const temp = await mkdtemp(resolve('.pytest_cache/browser-'));
const python = process.env.SQ1_TEST_PYTHON || resolve('.venv/Scripts/python.exe');
let server;
let browser;

async function start() {
  server = spawn(python, ['-m', 'tests.browser_server', temp], {stdio:['ignore','pipe','inherit']});
  const stream = createInterface({input:server.stdout});
  return await Promise.race([
    once(stream, 'line').then(([line]) => line),
    once(server, 'exit').then(([code]) => {throw new Error('Server exited: ' + code);}),
    delay(12000, null, {ref:false}).then(() => {throw new Error('Server startup timeout');}),
  ]);
}

try {
  let url = await start();
  browser = await chromium.launch({executablePath:process.env.SQ1_TEST_CHROMIUM});
  const context = await browser.newContext({viewport:{width:1366,height:768}});
  const external = [];
  await context.route('**/*', async route => {
    if (route.request().url().startsWith(url)) return route.continue();
    external.push(route.request().url());
    return route.abort();
  });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('dialog', dialog => dialog.accept());
  const timer = name => page.waitForSelector('#timer[data-state=' + name + ']');
  const setup = () => page.locator('#scramble').innerText();
  const algorithm = () => page.locator('#algorithm').innerText();
  const count = async expected => {
    await page.waitForFunction(value => document.querySelector('#quickStats .metric strong').textContent === String(value), expected);
  };
  const startTimer = async () => {
    await page.keyboard.down('Space');
    await timer('READY');
    await page.keyboard.up('Space');
    await timer('RUNNING');
  };

  await page.route(url + '/', async route => {
    // Simulate a Russian page from a server that predates localization.
    const response = await route.fetch();
    const html = (await response.text()).replace(/ data-messages="[^"]*"/, '')
      .replace(/^.*<select id="language".*$/m, '');
    await route.fulfill({response, body:html});
  }, {times:1});
  await page.goto(url);
  await page.waitForSelector('#shape svg');
  assert.equal(await page.locator('#language').count(), 0);
  assert.ok(await algorithm());
  await page.reload();
  await page.waitForSelector('#shape svg');
  assert.equal(await page.locator('#shape svg').count(), 2);
  assert.deepEqual(await page.locator('#shape svg > g').evaluateAll(
    layers => layers.map(layer => layer.getAttribute('transform'))),
  ['rotate(180 90 90)', 'rotate(180 90 90)']);
  const beforeLanguageSwitch = await setup();
  await page.locator('#language').selectOption('en');
  await page.waitForSelector('html[lang=en] #shape svg');
  assert.equal(await setup(), beforeLanguageSwitch);
  assert.equal(await page.locator('#next').innerText(), 'Next scramble');
  assert.equal(await page.locator('#selectedCount').innerText(), '169 / 169');
  assert.equal(await page.locator('#catalogCount').innerText(), 'SpeedCubeDB: 170 cards · 173 algs');
  assert.equal(await page.locator('#shape figcaption').last().innerText(), 'Bottom');
  assert.equal(await page.locator('#session option:checked').innerText(), 'Main');
  assert.doesNotMatch(await page.locator('body').innerText(), /[А-Яа-яЁё]/);
  await page.locator('#openStats').click();
  await page.waitForFunction(() => document.querySelector('#caseStats tbody').rows.length > 0);
  assert.equal(await page.locator('#chartHint').innerText(), 'No solves in this date range.');
  assert.doesNotMatch(await page.locator('#statsDialog').innerText(), /[А-Яа-яЁё]/);
  await page.locator('#statsDialog [data-close]').click();
  await page.reload();
  await page.waitForSelector('html[lang=en] #shape svg');
  await page.locator('#language').selectOption('ru');
  await page.waitForSelector('html[lang=ru] #shape svg');
  assert.ok(await algorithm());
  if (process.env.SQ1_TEST_SCREENSHOT) await page.screenshot({path:process.env.SQ1_TEST_SCREENSHOT});
  const original = await setup();
  const visible = await algorithm();
  await page.keyboard.press('Space');
  await timer('IDLE');
  assert.equal(await setup(), original);
  await page.keyboard.down('Space');
  await timer('READY');
  assert.equal(await algorithm(), visible);
  await page.keyboard.up('Space');
  await timer('RUNNING');
  assert.equal(await algorithm(), visible);
  await page.keyboard.press('a');
  await count(1);
  await timer('IDLE');
  assert.notEqual(await setup(), original);
  assert.ok(await algorithm());

  const beforeCancel = await setup();
  await startTimer();
  await page.keyboard.press('Escape');
  await timer('IDLE');
  assert.equal(await page.locator('#timer').innerText(), '0.00');
  assert.equal(await setup(), beforeCancel);
  await count(1);
  await page.locator('#search').focus();
  await page.keyboard.press('Space');
  await timer('IDLE');
  await page.locator('#search').fill('Kite');
  assert.ok(await page.locator('.caseRow').count());
  await page.locator('#search').fill('');
  await page.locator('#search').evaluate(element => element.blur());

  const failWrite = route => route.fulfill({
    status:503, contentType:'application/json', body:JSON.stringify({error:'Проверка ошибки записи'}),
  });
  await page.route('**/api/attempts', failWrite, {times:1});
  await startTimer();
  await page.keyboard.press('Space');
  await page.waitForSelector('#retry:not([hidden])');
  assert.equal(await setup(), beforeCancel);
  await count(1);
  await page.locator('#retry').click();
  await count(2);
  await timer('IDLE');

  await page.locator('.historyRow').first().click();
  assert.equal(await page.locator('#attemptDialog svg').count(), 2);
  await page.locator('#attemptDialog [data-close]').click();
  await page.locator('#openStats').click();
  await page.waitForFunction(() => document.querySelector('#caseStats tbody').rows.length > 0);
  assert.ok(await page.locator('#lineChart').isVisible());
  assert.equal(await page.locator('.bucket').count(), 7);
  await page.locator('#lineChart').click();
  await page.locator('#attemptDialog[open]').waitFor();
  await page.locator('#attemptDialog [data-close]').click();
  const filtered = page.waitForResponse(response => response.url().includes('days=7') && response.ok());
  await page.locator('#filterDays').selectOption('7');
  await filtered;
  await page.locator('#statsDialog [data-close]').click();

  await page.locator('#manageSessions').click();
  await page.locator('#sessionName').fill('Тестовая сессия');
  await page.locator('#newSession').click();
  await page.waitForSelector('#sessionDialog:not([open])', {state:'attached'});
  await count(0);
  await page.locator('#session').selectOption('default');
  await count(2);

  await page.locator('#trainerStage').selectOption('/obl/');
  await page.waitForURL(url + '/obl/');
  await page.waitForFunction(() => document.querySelector('#selectedCount').textContent === '185 / 185');
  await count(0);
  assert.equal(await page.locator('#trainerStage').inputValue(), '/obl/');
  assert.deepEqual(await page.locator('.groupHead button').evaluateAll(
    buttons => buttons.map(button => Number(button.getAttribute('aria-label').split(' ').at(-1)))),
  [1, 2, 3, 4, 5, 6]);
  await page.locator('#oblReference').click();
  assert.equal(await page.locator('#oblSolvedShape polygon[fill="#0a0a0a"]').count(), 8);
  assert.equal(await page.locator('#oblSolvedShape polygon[fill="#fff"]').count(), 8);
  await page.locator('#oblReferenceDialog [data-close]').click();
  for (const [stage, total] of [['co',7], ['eo',7], ['cp',8], ['ep',49]]) {
    const path = '/' + stage + '/';
    await page.locator('#trainerStage').selectOption(path);
    await page.waitForURL(url + path);
    await page.waitForFunction(expected => document.querySelector('#selectedCount').textContent === expected, total + ' / ' + total);
    await page.waitForSelector('#shape polygon');
    assert.ok(await algorithm());
    if (stage === 'ep') {
      await page.locator('#openStats').click();
      await page.waitForSelector('#filterSlices option[value="9"]', {state:'attached'});
      await page.locator('#statsDialog [data-close]').click();
    }
  }
  await page.locator('#trainerDiscipline').selectOption('/3-oll/');
  await page.waitForURL(url + '/3-oll/');
  await page.waitForSelector('#shape .cubeNet');
  assert.equal(await page.locator('#selectedCount').innerText(), '57 / 57');
  const ollGroups = () => page.locator('.groupHead button').evaluateAll(
    buttons => buttons.map(button => button.getAttribute('aria-label').split(' ').at(-1)));
  const expectedOllGroups = ['Точки', 'Угол', 'Палка', 'Крест'];
  assert.deepEqual(await ollGroups(), expectedOllGroups);
  await page.locator('#trainerStage').selectOption('/3-f2l/');
  await page.waitForURL(url + '/3-f2l/');
  await page.waitForSelector('#shape .cubeNet');
  const originalStick = await page.locator('#shape [data-face="D"] rect').first().getAttribute('fill');
  await page.locator('#cubeUp').selectOption('D');
  await page.waitForFunction(previous => document.querySelector('#shape [data-face="D"] rect').getAttribute('fill') !== previous, originalStick);
  const firstSetup = await setup();
  await page.locator('#cubeSlot').selectOption('BL');
  await page.waitForFunction(previous => document.querySelector('#scramble').innerText !== previous, firstSetup);
  await page.locator('#trainerDiscipline').selectOption('/4-l2e/');
  await page.waitForURL(url + '/4-l2e/');
  await page.waitForSelector('#shape .cubeNet[aria-label="4×4"]');
  await page.locator('#trainerStage').selectOption('/4-oll-plus/');
  await page.waitForURL(url + '/4-oll-plus/');
  await page.waitForSelector('#shape .cubeNet[aria-label="4×4"]');
  assert.deepEqual(await ollGroups(), expectedOllGroups);
  await page.locator('#language').selectOption('en');
  await page.waitForSelector('html[lang=en] .groupHead button');
  assert.deepEqual(await ollGroups(), ['Dot', 'L-shape', 'Line', 'Cross']);
  await page.locator('#language').selectOption('ru');
  await page.waitForSelector('html[lang=ru] .groupHead button');
  await page.locator('#trainerDiscipline').selectOption('/5-l2c/');
  await page.waitForURL(url + '/5-l2c/');
  await page.locator('#trainerStage').selectOption('/5-edges/');
  await page.waitForURL(url + '/5-edges/');
  await page.waitForSelector('#shape .cubeNet[aria-label="5×5"]');
  assert.deepEqual(await page.locator('.groupHead button').evaluateAll(
    buttons => buttons.map(button => button.getAttribute('aria-label').split(' ').at(-1))),
  ['L2E','L3E','L4E']);
  await page.locator('.groupHead button').nth(1).click();
  await page.locator('.caseRow').first().waitFor();
  assert.match(await page.locator('.caseRow').first().innerText(), /L3E/);
  await page.locator('#trainerDiscipline').selectOption('/');
  await page.waitForURL(url + '/');
  await count(2);
  assert.equal(await page.locator('#trainerStage').inputValue(), '/');

  await page.locator('#clearPool').click();
  await page.waitForSelector('#empty:not([hidden])');
  await page.locator('.groupHead input').first().check();
  await page.waitForSelector('#task:not([hidden])');
  const only = await page.locator('#caseName').innerText();
  assert.equal(only, 'Kite / Kite');
  await page.locator('#mode').selectOption('random');
  await page.waitForSelector('#cycle[hidden]', {state:'attached'});
  const beforeTurn = await setup();
  await page.locator('#finalTurn').check();
  await page.locator('#next').click();
  await page.waitForFunction(previous => document.querySelector('#scramble').innerText !== previous, beforeTurn);
  assert.match(await setup(), /\(-?\d+,-?\d+\)$/);
  assert.match(await algorithm(), /^\(-?\d+,-?\d+\)/);
  const beforeSkip = await setup();
  await page.locator('#next').click();
  await page.waitForFunction(previous => document.querySelector('#scramble').innerText !== previous, beforeSkip);
  assert.equal(await page.locator('#caseName').innerText(), only);
  await page.locator('#showSolution').uncheck();
  await page.waitForSelector('#copySolution[hidden]', {state:'attached'});
  assert.equal(await algorithm(), '');
  const beforeHiddenSkip = await setup();
  await page.locator('#next').click();
  await page.waitForFunction(previous => document.querySelector('#scramble').innerText !== previous, beforeHiddenSkip);
  assert.equal(await page.locator('#showSolution').isChecked(), false);
  assert.equal(await algorithm(), '');
  await page.reload();
  await Promise.race([
    page.waitForSelector('#task:not([hidden])'),
    page.waitForSelector('#tabBlock:not([hidden])').then(() => page.locator('#takeover').click()),
  ]);
  await page.waitForSelector('#task:not([hidden])');
  assert.equal(await algorithm(), '');
  await count(2);

  const second = await context.newPage();
  await second.goto(url);
  await second.waitForSelector('#tabBlock:not([hidden])');
  await second.close();
  for (const width of [1920,1366,620]) {
    await page.setViewportSize({width,height:width === 1920 ? 1080 : 768});
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    assert.equal(overflow, false, 'viewport width ' + width);
  }
  await page.locator('#shutdown').click();
  await page.getByText('Сервер остановлен', {exact:true}).waitFor();
  if (server.exitCode === null) assert.equal((await once(server,'exit'))[0],0);
  assert.equal(JSON.parse(await readFile(resolve(temp, 'history.json'),'utf8')).data.length, 2);

  url = await start();
  await page.goto(url);
  await page.waitForSelector('#task:not([hidden])');
  assert.equal(await page.locator('#caseName').innerText(), only);
  assert.equal(await page.locator('#mode').inputValue(), 'random');
  assert.equal(await page.locator('#finalTurn').isChecked(), true);
  assert.equal(await page.locator('#showSolution').isChecked(), false);
  assert.equal(await algorithm(), '');
  await count(2);
  await page.locator('#shutdown').click();
  await page.getByText('Сервер остановлен', {exact:true}).waitFor();
  if (server.exitCode === null) assert.equal((await once(server,'exit'))[0],0);
  assert.deepEqual(external, []);
  assert.deepEqual(errors, []);
  console.log('Chromium: keyboard FSM, solution visibility, retry, history, statistics, selection, layouts, shutdown, restart and offline requests passed.');
} finally {
  await browser?.close();
  if (server?.exitCode === null) {
    server.kill();
    await once(server, 'exit');
  }
  await rm(temp, {recursive:true, force:true});
}
