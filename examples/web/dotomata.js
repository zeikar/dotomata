/** @internal Shared with the demo for random access to individual frames. */
export async function loadSheet(motion, sheetUrl) {
  const { cell, foot, sheet_size: size, actions } = motion;
  const positive = n => Number.isSafeInteger(n) && n > 0;
  const inside = (n, limit) => Number.isSafeInteger(n) && n >= 0 && n < limit;
  if (!positive(cell?.width) || !positive(cell.height) ||
      !inside(foot?.x, cell.width) || !inside(foot?.y, cell.height) ||
      !Array.isArray(actions) || !actions.some(a => a?.name === 'idle')) {
    throw new Error('Expected a dotomata motion file with a cell, foot and idle action.');
  }

  const sheet = new Image();
  sheet.src = sheetUrl;
  sheet.alt = '';
  await sheet.decode();
  if (sheet.naturalWidth !== size?.width || sheet.naturalHeight !== size.height) {
    throw new Error('The PNG dimensions do not match the motion file.');
  }
  const clips = new Map();
  for (const action of actions) {
    if (typeof action?.name !== 'string' || !action.name || clips.has(action.name) || !positive(action.frame_ms) ||
        !Array.isArray(action.frames) || !action.frames.length ||
        !action.frames.every(f => inside(f?.x, size.width - cell.width + 1) &&
                                  inside(f?.y, size.height - cell.height + 1))) {
      throw new Error('Missing, duplicate or invalid action in the motion file.');
    }
    clips.set(action.name, action);
  }
  return { sheet, clips };
}

// The positioned parent marks the point where the character stands.
export async function createPlayer(anchor, motion, sheetUrl, scale = motion.display_scale) {
  if (!Number.isSafeInteger(scale) || scale <= 0) {
    throw new Error('Expected a positive integer scale. Pass one or set display_scale in the motion file.');
  }
  const { sheet, clips } = await loadSheet(motion, sheetUrl);
  const { cell, foot, sheet_size: size } = motion;
  const view = document.createElement('div');
  Object.assign(view.style, {
    position: 'absolute', overflow: 'hidden',
    width: cell.width * scale + 'px', height: cell.height * scale + 'px',
    left: -foot.x * scale + 'px', top: -(foot.y + 1) * scale + 'px',
  });
  Object.assign(sheet.style, {
    display: 'block', maxWidth: 'none', imageRendering: 'pixelated',
    width: size.width * scale + 'px', height: size.height * scale + 'px',
  });
  view.append(sheet);
  anchor.append(view);

  let request;
  function play(name) {
    const clip = clips.get(name);
    if (!clip) throw new Error('Unknown action: ' + name);
    cancelAnimationFrame(request);
    const start = performance.now();
    const count = clip.frames.length;
    let last;
    function tick(now) {
      // Use elapsed time so a slow display skips frames without stretching the motion.
      let index = Math.floor(Math.max(0, now - start) / clip.frame_ms);
      if (name === 'idle') index %= count;
      else if (index >= count && name !== 'down' && name !== 'guard') return play('idle');

      const frame = clip.frames[Math.min(index, count - 1)];
      if (frame !== last) {
        sheet.style.transform = `translate(${-frame.x * scale}px, ${-frame.y * scale}px)`;
        last = frame;
      }
      if (index < count) request = requestAnimationFrame(tick);
    }
    tick(start);
  }

  play('idle');
  return {
    play,
    destroy() {
      cancelAnimationFrame(request);
      view.remove();
    },
  };
}
