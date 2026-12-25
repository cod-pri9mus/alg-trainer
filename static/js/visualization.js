import {t} from './i18n.js';
import {questTemplates} from './quest-templates.js';
import {ftoTemplate} from './fto-template.js';

const NS = 'http://www.w3.org/2000/svg';
const puzzleNames = {pyraminx: 'Пирамидка', megaminx: 'Мегаминкс', skewb: 'Скьюб', fto: 'FTO'};
const puzzleTemplates = {...questTemplates, fto: ftoTemplate};
export const colorFaces = [
  ['U','Жёлтый'], ['D','Белый'], ['R','Красный'], ['L','Оранжевый'],
  ['F','Зелёный'], ['B','Синий'],
];
const normals = {U:[0,1,0], D:[0,-1,0], R:[1,0,0], L:[-1,0,0], F:[0,0,1], B:[0,0,-1]};
const colors = {U:'#f8db46', D:'#f2f5fa', R:'#e9494d', L:'#ff982e', F:'#47bd75', B:'#4e8cf2'};
export const oppositeFace = {U:'D',D:'U',R:'L',L:'R',F:'B',B:'F'};
function element(tag, attributes) {
  const result = document.createElementNS(NS, tag);
  Object.entries(attributes).forEach(([key, value]) => result.setAttribute(key, value));
  return result;
}

function point(unit, radius) {
  const angle = -Math.PI / 2 - unit * Math.PI / 6;
  return [90 + radius * Math.cos(angle), 90 + radius * Math.sin(angle)];
}

function drawCube(target, shape, [top, front]) {
  const [x,y,z] = normals[top];
  const [a,b,c] = normals[front];
  const right = Object.keys(normals).find(face => normals[face].join() === [y*c-z*b,z*a-x*c,x*b-y*a].join());
  const palette = {U:top, F:front, R:right, D:oppositeFace[top],
    B:oppositeFace[front], L:oppositeFace[right]};
  const positions = {U:[1,0],L:[0,1],F:[1,1],R:[2,1],B:[3,1],D:[1,2]};
  const {size, cube} = shape;
  const sticker = 20;
  const spacing = size * sticker + 8;
  const svg = element('svg', {class:'cubeNet', viewBox:'0 0 ' + (4 * spacing) + ' ' + (3 * spacing),
    role:'img', 'aria-label':size + '×' + size});
  for (const [face, [col,row]] of Object.entries(positions)) {
    const group = element('g', {'data-face':face});
    cube[face].forEach((value, i) => {
      group.append(element('rect', {
        x:4 + col*spacing + i%size*sticker, y:4 + row*spacing + Math.floor(i/size)*sticker,
        width:sticker-1, height:sticker-1, rx:2, fill:colors[palette[value]],
      }));
    });
    svg.append(group);
  }
  target.append(svg);
}

export function drawShape(target, shape, palette = ['U','F']) {
  target.replaceChildren();
  if (shape?.puzzle && Object.hasOwn(puzzleTemplates, shape.puzzle)) {
    const svg = new DOMParser().parseFromString(puzzleTemplates[shape.puzzle], 'image/svg+xml').documentElement;
    svg.setAttribute('class', 'cubeNet');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', t(puzzleNames[shape.puzzle]));
    svg.querySelectorAll('[id*="-l"][fill]').forEach((sticker, index) => {
      sticker.setAttribute('fill', shape.stickers[index]);
    });
    target.append(svg);
    return;
  }
  if (shape?.cube) {
    drawCube(target, shape, palette);
    return;
  }
  if (!shape?.layers) return;
  for (const [index, boundaries] of shape.layers.entries()) {
    const figure = document.createElement('figure');
    const caption = document.createElement('figcaption');
    caption.textContent = index === 0 ? t('Верх') : t('Низ');
    const svg = element('svg', {viewBox: '0 0 180 180', 'aria-hidden': 'true'});
    const layer = element('g', {transform: 'rotate(180 90 90)'});
    boundaries.forEach((start, i) => {
      const end = boundaries[i + 1] ?? boundaries[0] + 12;
      const points = [[90, 90], point(start, 62)];
      if (end - start === 2) {
        points.push(point(start + 1, 62 * (Math.cos(Math.PI / 6) + .5)));
      }
      points.push(point(end, 62));
      const sticker = shape.colors?.[index]?.[i];
      layer.append(element('polygon', {
        points: points.map(pair => pair.join(',')).join(' '),
        fill: sticker === 'black' ? '#0a0a0a'
          : sticker === 'white' ? '#fff' : index === 0 ? '#f3d06c' : '#ecedf3',
        stroke: sticker ? '#737989' : '#232630', 'stroke-width': '2', 'stroke-linejoin': 'round',
      }));
      const sides = shape.sides?.[index]?.[i] ?? [];
      const inset = ([x, y]) => [90 + .88 * (x - 90), 90 + .88 * (y - 90)];
      sides.forEach((color, side) => {
        const a = points[side + 1];
        const b = points[side + 2];
        layer.append(element('polygon', {
          points: [a, b, inset(b), inset(a)].map(pair => pair.join(',')).join(' '),
          fill: color, stroke: '#24262d', 'stroke-width': '1',
        }));
      });
    });
    layer.append(element('line', {x1:90, y1:4, x2:90, y2:176, stroke:'#626a7c',
      'stroke-width':2, 'stroke-dasharray':'5 4'}));
    layer.append(element('circle', {cx:90, cy:9, r:3, fill:'#9da8bc'}));
    svg.append(layer);
    figure.append(svg, caption);
    target.append(figure);
  }
  if (shape.show_equator) {
    const equator = document.createElement('span');
    equator.className = 'equatorStatus';
    equator.textContent = t(shape.flipped ? 'Экватор перевёрнут' : 'Экватор ровный');
    target.append(equator);
  }
}
