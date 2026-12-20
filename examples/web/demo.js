import { createPlayer } from './dotomata.js';

const stage = document.querySelector('#stage');
const anchor = document.querySelector('#anchor');
const actions = document.querySelector('#actions');
const files = document.querySelector('#files');
const open = document.querySelector('#open');
const error = document.querySelector('#error');
let player;
let resize;

async function show(motion, url, sample = false) {
  const next = await createPlayer(anchor, motion, url, 1);
  player?.destroy();
  player = next;
  const { cell, foot } = motion;
  resize = () => {
    // The sample occupies just 17 × 15 pixels of its cell. Leave its lunge room on the right.
    const width = sample ? 36 : 2 * Math.max(foot.x, cell.width - foot.x);
    const height = sample ? 25 : Math.max((foot.y + 1) / 0.75, (cell.height - foot.y - 1) / 0.25);
    const scale = Math.max(1, Math.floor(Math.min(stage.clientWidth / width, stage.clientHeight / height)));
    anchor.style.transform = `scale(${scale})`;
  };
  resize();
  document.querySelector('#unit').textContent = motion.unit;
  const count = motion.actions.reduce((n, a) => n + a.frames.length, 0);
  document.querySelector('#details').textContent = `${cell.width} × ${cell.height} cell · ${count} frames`;
  actions.replaceChildren(...motion.actions.map(action => {
    const button = document.createElement('button');
    button.textContent = action.name;
    button.title = `${action.frames.length} frames · ${action.frame_ms} ms each`;
    button.onclick = () => player.play(action.name);
    return button;
  }));
}

window.addEventListener('resize', () => resize?.());
open.onclick = () => files.click();
files.onchange = async () => {
  const selection = [...files.files];
  if (!selection.length) return;
  open.disabled = true;
  error.textContent = '';
  let url;
  try {
    const json = selection.find(f => f.name.endsWith('_motion.json'));
    if (!json) throw new Error('Select the motion JSON together with its sheet PNG.');
    const motion = JSON.parse(await json.text());
    const sheet = selection.find(f => f.name === motion.sheet && f.name.endsWith('_sheet.png'));
    if (!sheet) throw new Error('Select the matching sheet PNG with the motion JSON.');
    url = URL.createObjectURL(sheet);
    await show(motion, url);
  } catch (e) {
    error.textContent = e.message;
  } finally {
    if (url) URL.revokeObjectURL(url);
    files.value = '';
    open.disabled = false;
  }
};

open.disabled = true;
try {
  const response = await fetch('../dewdrop/dewdrop_motion.json');
  if (!response.ok) throw new Error('Cannot load Dewdrop. Serve the examples directory over HTTP.');
  const motion = await response.json();
  await show(motion, new URL(motion.sheet, response.url), true);
} catch (e) {
  document.querySelector('#unit').textContent = 'Open a sprite';
  error.textContent = e.message;
} finally {
  open.disabled = false;
}
