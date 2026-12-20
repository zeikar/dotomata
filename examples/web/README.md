# Play a dotomata sprite on the web

## Try the demo

[Open the sprite player](https://zeikar.dev/dotomata/) and choose **Attack** to see [Dewdrop](../dewdrop/) lunge. Click the thumbnail with the gold diamond to freeze the strike frame. **Blink** and **Down** each have just one frame in this sample.

- Press **Space** to pause or resume the preview. Use **←** and **→** to step through the selected action or pick a thumbnail. The speed menu ranges from 0.25× to 2×.
- Switch to the checkerboard to inspect transparent edges. Use fullscreen for a closer look on supported browsers.
- Drop a matching `_motion.json` and `_sheet.png` onto the page or select both with **Open files**. Both files stay in your browser. **Back to Dewdrop** restores the sample.

To run the demo locally, serve the examples directory from the repository root.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory examples
```

Open [the local player](http://127.0.0.1:8000/web/). The demo uses JavaScript modules and fetches its starting sprite over HTTP.

## Use it on your page

Copy [dotomata.js](dotomata.js) next to your HTML. Copy the PNG and JSON from the same build into a `sprites/` folder next to them. For the sample, use `dewdrop_sheet.png` and `dewdrop_motion.json`.

```html
<div style="position: relative; height: 320px">
  <div id="slime" style="position: absolute; left: 50%; bottom: 40px"></div>
</div>
<button id="attack">Attack</button>
<script type="module">
  import { createPlayer } from './dotomata.js';

  const response = await fetch('./sprites/dewdrop_motion.json');
  if (!response.ok) throw new Error('Cannot load motion JSON');
  const motion = await response.json();
  const sheet = new URL(motion.sheet, response.url);
  const player = await createPlayer(document.querySelector('#slime'), motion, sheet);
  document.querySelector('#attack').onclick = () => player.play('attack');
</script>
```

With Vite, import the JSON and the PNG URL directly. Passing the URL separately works even when the bundler renames the image.

```js
import { createPlayer } from './dotomata.js';
import motion from './sprites/dewdrop_motion.json';
import sheet from './sprites/dewdrop_sheet.png?url';

const player = await createPlayer(document.querySelector('#slime'), motion, sheet, 4);
```

## Placement and playback

The demo loops the selected action for inspection. In a game, `createPlayer` uses the following playback rules.

- The positioned element is the anchor for the character's feet. Move the anchor to move the character. The optional fourth argument is a positive integer scale, defaulting to `motion.display_scale`.
- The player clips the sheet to one cell, uses [pixelated scaling](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/image-rendering) and selects frames by elapsed time on [requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).
- `player.play(name)` starts an action immediately. `idle` loops. `down` and `guard` hold the last frame. Other actions return to idle. Trigger `blink` occasionally if your unit has it. Action names and strike timing are in the [motion JSON](../../docs/sprites.md#the-motion-json).
- Call `player.destroy()` when removing the character. It stops the animation and removes the sprite element.
