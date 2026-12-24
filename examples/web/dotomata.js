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
  const playback = new Map();
  const frames = new Map();
  // Older motion files have no playback field; players then went by these names.
  const legacy = name => ['idle', 'walk', 'run', 'sit'].includes(name) ? 'loop'
    : ['down', 'guard', 'cheer'].includes(name) ? 'hold' : 'once';
  const hasOverlays = actions.some(a => a?.overlay != null);
  for (const action of actions) {
    if (typeof action?.name !== 'string' || !action.name || clips.has(action.name) || !positive(action.frame_ms) ||
        !Array.isArray(action.frames) || !action.frames.length ||
        !action.frames.every(f => inside(f?.x, size.width - cell.width + 1) &&
                                  inside(f?.y, size.height - cell.height + 1)) ||
        !['loop', 'hold', 'once', undefined].includes(action.playback)) {
      throw new Error('Missing, duplicate or invalid action in the motion file.');
    }
    if (hasOverlays) {
      for (const frame of action.frames) {
        if (typeof frame.name !== 'string' || !frame.name || frames.has(frame.name)) {
          throw new Error('Expected unique frame names for overlays.');
        }
        frames.set(frame.name, frame);
      }
    }
    clips.set(action.name, action);
    playback.set(action.name, action.playback ?? legacy(action.name));
  }
  const overlays = new Map();
  for (const action of actions) {
    if (action.overlay == null) continue;
    const { x, y, width, height, positions } = action.overlay;
    const fits = p => inside(p?.x, cell.width - width + 1) && inside(p?.y, cell.height - height + 1);
    if (action.frames.length !== 1 || !positive(width) || !positive(height) ||
        !fits(action.overlay) || !Array.isArray(positions) || !positions.length) {
      throw new Error('Invalid overlay for ' + action.name);
    }
    const targets = new Map();
    for (const position of positions) {
      const frame = frames.get(position?.frame);
      if (!frame || targets.has(frame) || !fits(position)) {
        throw new Error('Invalid overlay position for ' + action.name);
      }
      targets.set(frame, position);
    }
    const image = document.createElement('canvas');
    image.width = width;
    image.height = height;
    const source = action.frames[0];
    image.getContext('2d').drawImage(sheet, source.x + x, source.y + y, width, height, 0, 0, width, height);
    overlays.set(action.name, { image, targets });
  }

  // Both players use the motion clock. A blink can span two or more different leg poses.
  function movementBlink(clip) {
    const eyes = overlays.get('blink');
    // Idle blinks with its own frame; other looping actions (walk, run, sit) get the eyes laid over them.
    if (!eyes || playback.get(clip.name) !== 'loop' || clip.name === 'idle') return null;
    const duration = clips.get('blink').frame_ms;
    let next;
    function reset(now) { next = now + 2000 + Math.random() * 3000; }
    function at(frame, now) {
      if (now >= next + duration) reset(now);
      return now >= next ? eyes.targets.get(frame) : undefined;
    }
    return { image: eyes.image, reset, at };
  }
  return { sheet, clips, playback, movementBlink };
}

// The positioned parent marks the point where the character stands.
export async function createPlayer(anchor, motion, sheetUrl, scale = motion.display_scale) {
  if (!Number.isSafeInteger(scale) || scale <= 0) {
    throw new Error('Expected a positive integer scale. Pass one or set display_scale in the motion file.');
  }
  const { sheet, clips, playback, movementBlink } = await loadSheet(motion, sheetUrl);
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

  let request, blink;
  function play(name) {
    const clip = clips.get(name);
    if (!clip) throw new Error('Unknown action: ' + name);
    cancelAnimationFrame(request);
    const start = performance.now();
    const count = clip.frames.length;
    if (blink) blink.image.remove();
    blink = movementBlink(clip);
    if (blink) {
      const { image } = blink;
      Object.assign(image.style, {
        display: 'none', position: 'absolute', imageRendering: 'pixelated',
        width: image.width * scale + 'px', height: image.height * scale + 'px',
      });
      view.append(image);
      blink.reset(start);
    }
    let last, lastPosition;
    function tick(now) {
      // Use elapsed time so a slow display skips frames without stretching the motion.
      let index = Math.floor(Math.max(0, now - start) / clip.frame_ms);
      const mode = playback.get(name);
      if (mode === 'loop') index %= count;
      else if (index >= count && mode === 'once') return play('idle');

      const frame = clip.frames[Math.min(index, count - 1)];
      if (frame !== last) {
        sheet.style.transform = `translate(${-frame.x * scale}px, ${-frame.y * scale}px)`;
        last = frame;
      }
      const position = blink?.at(frame, now);
      if (position !== lastPosition) {
        // An inline style, so a page's CSS reset cannot show the closed eyes all the time.
        blink.image.style.display = position ? 'block' : 'none';
        if (position) {
          blink.image.style.left = position.x * scale + 'px';
          blink.image.style.top = position.y * scale + 'px';
        }
        lastPosition = position;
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
