import { loadSheet } from './dotomata.js';

const stage = document.querySelector('#stage');
const anchor = document.querySelector('#anchor');
const sprite = document.querySelector('#sprite');
const actions = document.querySelector('#actions');
const icons = [...document.querySelector('#icons').content.children];
const frames = document.querySelector('#frames');
const play = document.querySelector('#play');
const prev = document.querySelector('#prev');
const next = document.querySelector('#next');
const speed = document.querySelector('#speed');
const counter = document.querySelector('#counter');
const files = document.querySelector('#files');
const open = document.querySelector('#open');
const reset = document.querySelector('#reset');
const drop = document.querySelector('#drop');
const error = document.querySelector('#error');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

let clip, index, request, start, draw, resize;
let running = false;
new ResizeObserver(() => resize?.()).observe(stage);

// Measure all poses once. A fixed scale and foot point keep a lunge from
// moving the camera, even when most of the sheet is transparent padding.
function measure(sheet, { cell, actions }) {
  const canvas = document.createElement('canvas');
  canvas.width = cell.width;
  canvas.height = cell.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  const bounds = new Map();
  let left = cell.width, top = cell.height, right = 0, bottom = 0;
  for (const action of actions) {
    ctx.clearRect(0, 0, cell.width, cell.height);
    for (const frame of action.frames) ctx.drawImage(sheet, -frame.x, -frame.y);
    const { data } = ctx.getImageData(0, 0, cell.width, cell.height);
    let x0 = cell.width, y0 = cell.height, x1 = 0, y1 = 0;
    for (let i = 3; i < data.length; i += 4) {
      if (!data[i]) continue;
      const pixel = (i - 3) / 4;
      const x = pixel % cell.width;
      const y = Math.floor(pixel / cell.width);
      x0 = Math.min(x0, x);
      y0 = Math.min(y0, y);
      x1 = Math.max(x1, x + 1);
      y1 = Math.max(y1, y + 1);
    }
    if (!x1) throw new Error('The sheet contains an empty action.');
    bounds.set(action, { x: x0, y: y0, width: x1 - x0, height: y1 - y0 });
    left = Math.min(left, x0);
    top = Math.min(top, y0);
    right = Math.max(right, x1);
    bottom = Math.max(bottom, y1);
  }
  return { bounds, left, top, right, bottom };
}

function seek(i) {
  frames.children[index]?.removeAttribute('aria-current');
  index = (i + clip.frames.length) % clip.frames.length;
  frames.children[index].setAttribute('aria-current', 'true');
  counter.textContent = (index + 1) + ' / ' + clip.frames.length;
  draw(clip.frames[index]);
}

function tick(now) {
  const i = Math.floor(Math.max(0, now - start) * speed.value / clip.frame_ms) % clip.frames.length;
  if (i !== index) seek(i);
  request = requestAnimationFrame(tick);
}

function setPlaying(value) {
  cancelAnimationFrame(request);
  running = value && clip.frames.length > 1;
  play.classList.toggle('playing', running);
  play.ariaLabel = running ? 'Pause' : 'Play';
  play.title = play.ariaLabel + ' (Space)';
  if (running) {
    start = performance.now() - index * clip.frame_ms / speed.value;
    request = requestAnimationFrame(tick);
  }
}

function inspect(i) {
  setPlaying(false);
  seek(i);
}

play.onclick = () => setPlaying(!running);
prev.onclick = () => inspect(index - 1);
next.onclick = () => inspect(index + 1);
speed.onchange = () => setPlaying(running);
document.addEventListener('keydown', event => {
  if (!clip || event.altKey || event.metaKey || event.ctrlKey || event.target.matches('select, input')) return;
  if (event.key === 'ArrowLeft') prev.click();
  else if (event.key === 'ArrowRight') next.click();
  else if (event.code === 'Space' && !event.target.closest('button, a')) play.click();
  else return;
  event.preventDefault();
});

async function show(motion, url, sample) {
  const { sheet, clips } = await loadSheet(motion, url);
  const { bounds, left, top, right, bottom } = measure(sheet, motion);
  const { foot, cell } = motion;
  const idle = clips.get('idle');
  const pose = bounds.get(idle);
  const unit = motion.unit || 'Sprite';
  const count = motion.actions.reduce((n, action) => n + action.frames.length, 0);
  document.querySelector('#unit').textContent = unit;
  document.querySelector('#details').textContent = `${cell.width} × ${cell.height} px · ${count} frames`;
  document.querySelector('.timeline').hidden = false;
  reset.hidden = sample;
  anchor.hidden = false;
  sprite.width = right - left;
  sprite.height = bottom - top;

  resize = () => {
    const h = stage.clientHeight;
    const ground = foot.y + 1;
    const fit = Math.min(h * .46 / pose.height, h * .7 / Math.max(1, ground - top),
      h * .15 / Math.max(1, bottom - ground),
      stage.clientWidth * .46 / Math.max(foot.x - left, right - foot.x));
    const scale = fit < 1 ? fit : Math.floor(fit);
    anchor.style.width = pose.width * scale + 'px';
    anchor.style.height = pose.height * scale + 'px';
    sprite.style.left = (left - foot.x) * scale + 'px';
    sprite.style.top = (top - ground) * scale + 'px';
    sprite.style.width = sprite.width * scale + 'px';
    sprite.style.height = sprite.height * scale + 'px';
  };
  resize();

  const ctx = sprite.getContext('2d');
  draw = frame => {
    ctx.clearRect(0, 0, sprite.width, sprite.height);
    ctx.drawImage(sheet, -frame.x - left, -frame.y - top);
  };

  function select(action) {
    clip = action;
    sprite.ariaLabel = unit + ' · ' + clip.name;
    for (const button of actions.children) button.ariaPressed = String(button.value === clip.name);
    document.querySelector('#duration').textContent = clip.frame_ms + ' ms';
    prev.disabled = next.disabled = play.disabled = clip.frames.length === 1;
    const { x, y, width, height } = bounds.get(clip);
    frames.replaceChildren(...clip.frames.map((frame, i) => {
      const button = document.createElement('button');
      if (i === clip.strike_frame) button.className = 'strike';
      const label = 'Frame ' + (i + 1) + (i === clip.strike_frame ? ' (strike)' : '');
      button.title = button.ariaLabel = label;
      const thumb = document.createElement('canvas');
      thumb.width = width;
      thumb.height = height;
      thumb.getContext('2d').drawImage(sheet, -frame.x - x, -frame.y - y);
      button.append(thumb);
      button.onclick = () => inspect(i);
      return button;
    }));
    frames.scrollLeft = 0;
    seek(0);
    setPlaying(!reducedMotion.matches);
  }

  actions.replaceChildren(...motion.actions.map(action => {
    const button = document.createElement('button');
    button.value = action.name;
    const icon = icons.find(svg => svg.getAttribute('class') === action.name);
    if (icon) button.append(icon.cloneNode(true));
    button.append(action.name);
    button.onclick = () => select(action);
    return button;
  }));
  select(idle);
}

const grid = document.querySelector('#grid');
grid.onclick = () => {
  grid.ariaPressed = String(stage.classList.toggle('grid'));
};
const player = document.querySelector('#player');
const expand = document.querySelector('#expand');
expand.hidden = !document.fullscreenEnabled;
expand.onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await player.requestFullscreen();
  } catch (e) {
    error.textContent = 'Cannot change fullscreen mode. ' + e.message;
  }
};
document.onfullscreenchange = () => {
  expand.title = expand.ariaLabel = document.fullscreenElement ? 'Exit fullscreen' : 'Enter fullscreen';
};

async function load(selection) {
  open.disabled = reset.disabled = true;
  error.textContent = '';
  let url;
  try {
    if (!selection) {
      const response = await fetch(document.querySelector('[data-sample]').dataset.sample);
      if (!response.ok) throw new Error('Cannot load Dewdrop. Serve the examples directory over HTTP.');
      const motion = await response.json();
      await show(motion, new URL(motion.sheet, response.url), true);
      return;
    }
    const json = selection.filter(file => file.name.endsWith('_motion.json'));
    if (json.length !== 1) throw new Error('Choose one _motion.json together with its _sheet.png.');
    const motion = JSON.parse(await json[0].text());
    const sheet = selection.find(file => file.name === motion?.sheet && file.name.endsWith('_sheet.png'));
    if (!sheet) throw new Error('Choose the matching _sheet.png with your _motion.json.');
    url = URL.createObjectURL(sheet);
    await show(motion, url, false);
  } catch (e) {
    if (!clip) document.querySelector('#unit').textContent = 'Open a sprite';
    error.textContent = e instanceof SyntaxError ? 'Cannot read the motion JSON. Check its contents.' : e.message;
  } finally {
    if (url) URL.revokeObjectURL(url);
    open.disabled = reset.disabled = false;
  }
}

open.onclick = () => files.click();
reset.onclick = () => load();
files.onchange = () => {
  if (files.files.length) load([...files.files]);
  files.value = '';
};
window.ondragover = event => {
  if (!event.dataTransfer.types.includes('Files')) return;
  event.preventDefault();
  drop.hidden = open.disabled;
};
window.ondragleave = event => {
  if (!event.relatedTarget) drop.hidden = true;
};
window.ondrop = event => {
  event.preventDefault();
  drop.hidden = true;
  if (!open.disabled && event.dataTransfer.files.length) load([...event.dataTransfer.files]);
};
load();
