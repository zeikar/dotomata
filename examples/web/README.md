# Play a dotomata sprite on the web

## Try the demo

[Open the sprite player](https://zeikar.dev/dotomata/) and choose **Attack** to see [Dewdrop](https://zeikar.dev/dotomata/#dewdrop) lunge, [Penny](https://zeikar.dev/dotomata/#penny) bash with her shield or [Lumi](https://zeikar.dev/dotomata/#lumi) shoot her bow. Click the thumbnail with the gold diamond to freeze the strike frame.

- On Penny or Lumi, compare **Walk** and **Run**. Step through the run to see both feet leave the ground on the fourth and eighth frames.
- During **Idle** all three samples blink every few loops. During **Walk** and **Run**, Penny and Lumi close their eyes for 120 ms after a random wait of 2 to 5 seconds at 1×. Both the eyes and the stride follow the speed menu. Choose **Blink** to hold the full pose. Pausing or stepping shows the original frames.
- Press **Space** to pause or resume the preview. Use **←** and **→** to step through the selected action or pick a thumbnail. The speed menu ranges from 0.25× to 2×.
- Switch to the checkerboard to inspect transparent edges. Use fullscreen for a closer look on supported browsers.
- Drop a matching `_motion.json` and `_sheet.png` onto the page or select both with **Open files**. Both files stay in your browser. Select any sample to switch back.

To run the demo locally, serve the examples directory from the repository root.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory examples
```

Open [the local player](http://127.0.0.1:8000/web/). The demo uses JavaScript modules and fetches its starting sprite over HTTP.

## Use it on your page

Copy [dotomata.js](dotomata.js) next to your HTML. Copy the sheet PNG and motion JSON from [Dewdrop](../dewdrop/) into a `sprites/` folder next to them. To try [Penny](../penny/) or [Lumi](../lumi/), copy the corresponding pair and change the fetch path to `./sprites/penny_motion.json` or `./sprites/lumi_motion.json`.

```html
<div style="position: relative; height: 320px">
  <div id="unit" style="position: absolute; left: 50%; bottom: 40px"></div>
</div>
<button id="attack">Attack</button>
<script type="module">
  import { createPlayer } from './dotomata.js';

  const response = await fetch('./sprites/dewdrop_motion.json');
  if (!response.ok) throw new Error('Cannot load motion JSON');
  const motion = await response.json();
  const sheet = new URL(motion.sheet, response.url);
  const player = await createPlayer(document.querySelector('#unit'), motion, sheet);
  document.querySelector('#attack').onclick = () => player.play('attack');
</script>
```

With Vite, import the JSON and the PNG URL directly. Passing the URL separately works even when the bundler renames the image.

```js
import { createPlayer } from './dotomata.js';
import motion from './sprites/dewdrop_motion.json';
import sheet from './sprites/dewdrop_sheet.png?url';

const player = await createPlayer(document.querySelector('#unit'), motion, sheet, 4);
```

## Placement and playback

The demo loops the selected action for inspection. In a game, `createPlayer` uses the following playback rules.

- The positioned element is the anchor for the character's feet. Move the anchor to move the character. The optional fourth argument is a positive integer scale, defaulting to `motion.display_scale`. Pass one if your motion file has no `display_scale`.
- The player clips the sheet to one cell, uses [pixelated scaling](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/image-rendering) and selects frames by elapsed time on [requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).
- `player.play(name)` starts an action immediately. Each action plays as its `playback` in the [motion JSON](../../docs/sprites.md#the-motion-json) says: `loop`, `hold` the last frame, or `once` and return to idle. Older motion files without the field fall back to the names (`idle`, `walk`, `run`, `sit` loop; `down`, `guard`, `cheer` hold). Action names and strike timing are in the motion JSON too.
- For Penny or Lumi, call `player.play('walk')` or `player.play('run')` once when her pace changes and `player.play('idle')` when she stops. Both [cycles](../../docs/sprites.md#walking-and-running) play in place. Move the anchor separately.
- Call `player.destroy()` when removing the character. It stops the animation and removes the sprite element.

## Blinking in a game

`createPlayer` automatically blinks during `walk`, `run` and `sit` when the motion file includes a [blink overlay](../../docs/sprites.md#expression-overlays). It keeps the current foot position and frame timing. Starting another action removes the overlay. Older sheets without this metadata keep playing with open eyes.

During idle, the game controls blinking. Call `const stopBlinking = blinkWhileIdle(player, motion)` when the character enters idle. Call `stopBlinking()` before another action or before destroying the player. An explicit `player.play('blink')` starts the full pose and returns to idle, so a pending call can interrupt movement or combat.

```js
function blinkWhileIdle(player, motion) {
  let timer;
  function schedule() {
    timer = setTimeout(() => {
      player.play('blink');
      schedule();
    }, 2000 + Math.random() * 3000);
  }
  if (motion.actions.some(action => action.name === 'blink')) schedule();
  return () => clearTimeout(timer);
}
```

All three samples return to the start of `idle` after 120 ms. To keep the breathing rhythm steady, [the demo](demo.js) draws the blink over the first 120 ms of an idle loop.
