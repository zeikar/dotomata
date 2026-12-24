# Play a dotomata sprite in Unity

This Unity 6 package imports a sprite sheet and its motion table. A `DotomataPlayer` changes the sprite on a `SpriteRenderer` at the times in the table. You can use it without an Animator, Python or an image generator.

## Install

In Unity's Package Manager, open **+ → Install package from git URL** and paste the following [Git dependency](https://docs.unity3d.com/6000.0/Documentation/Manual/upm-ui-giturl.html).

```text
https://github.com/zeikar/dotomata.git?path=/unity
```

For a local checkout use **Install package from disk** and choose `unity/package.json`. The package includes the 2D Sprite dependency. If your game uses assembly definitions, reference `Dotomata.Runtime`.

## Create a player

1. Copy `dewdrop_sheet.png` and `dewdrop_motion.json` from the [Dewdrop sample](https://github.com/zeikar/dotomata/tree/main/examples/dewdrop) into your project's `Assets/Dotomata/dewdrop/`. For your own unit, copy the matching files from `build/sprites/<id>/`. Keep their names and put the JSON beside the PNG.
2. Select `dewdrop_sheet.png` in the Project window and choose **Assets → dotomata → Create Player**. This adds a GameObject at the origin with the first idle frame visible. Save the scene.
3. Press Play. The slime should breathe in a loop. If it looks tiny, try an orthographic camera at `(0, 0, -10)` with Size `0.3`. Dewdrop is only 15 pixels tall.

```text
Assets/Dotomata/dewdrop/
  dewdrop_motion.json
  dewdrop_sheet.png
  dewdrop_mask.png       optional, for a separate white silhouette
```

For [Penny](https://github.com/zeikar/dotomata/tree/main/examples/penny) or [Lumi](https://github.com/zeikar/dotomata/tree/main/examples/lumi), use `Assets/Dotomata/penny/` or `Assets/Dotomata/lumi/` and run **Create Player** on the corresponding sheet. Both characters are 80 pixels tall, so try an orthographic Size of `1`. Call `Play("walk")` or `Play("run")` once when the pace changes and `Play("idle")` when the character stops. Both cycles play in place. Move the GameObject separately. Use `Play("attack")` for Lumi's bow shot or Penny's shield bash. Penny can also raise her shield with `Play("guard")`.

Only matching sheets and masks under `Assets/Dotomata/` are processed. Each PNG gets its own motion asset. You can also assign the imported sheet to **Motion** on an existing `DotomataPlayer`. If the menu is unavailable, check the Console for a missing or mismatched JSON, then reimport the PNG.

## Trigger an action

Put this component on the same GameObject. Call `Attack()` from your game code or a button.

```csharp
using Dotomata;
using UnityEngine;

public sealed class Slime : MonoBehaviour
{
    public void Attack() => GetComponent<DotomataPlayer>().Play("attack");
}
```

`Play` starts the named action immediately. Each clip plays as the JSON's `playback` says (`clip.playback`): `loop`, `hold` the last frame until the next call, or `once` and return to idle. By default `idle`, `walk`, `run` and `sit` loop, `down`, `guard` and `cheer` hold, and `attack`, `hit` and optional `blink` play once. Older JSON without the field falls back to those names. Use the names present in your JSON.

For hit timing, read `player.motion.GetClip("attack")`. The strike starts at `strikeFrame * frameMs` milliseconds from the start of the action. A strike frame of `-1` means there is no strike.

## Blinking

During `walk`, `run` and `sit`, the player automatically blinks after a random wait of 2 to 5 seconds if the motion file includes a [blink overlay](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#expression-overlays). The importer slices the eyes from the existing blink pose. The player uses a child `SpriteRenderer` to follow the moving face for the blink duration. The body animation continues on its own clock. Older files and white masks keep their original playback.

During idle, the game controls blinking. Add this coroutine to your component and call `StartCoroutine(nameof(BlinkWhileIdle))` on entering idle. Call `StopCoroutine(nameof(BlinkWhileIdle))` on leaving idle. An explicit `Play("blink")` starts the full pose and can interrupt movement or combat.

```csharp
System.Collections.IEnumerator BlinkWhileIdle()
{
    var player = GetComponent<DotomataPlayer>();
    if (!System.Array.Exists(player.motion.clips, clip => clip.name == "blink"))
        yield break;

    while (true)
    {
        yield return new WaitForSeconds(Random.Range(2f, 5f));
        player.Play("blink");
    }
}
```

All three samples play `blink` for 120 ms and then restart `idle`.

## Rebuild

Replace the PNG and JSON in place and keep Unity's `.meta` files. The importer tracks the JSON and keeps frame references stable by filename and frame name. The player uses the table's frame order even if the rows move. It slices equally sized cells with a pivot at the [foot point](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#the-motion-json). Every import also sets 100 pixels per unit, point filtering, clamped wrapping, no mipmaps, no compression and full-rect sprite meshes, so changes to those settings in the Inspector are overwritten on the next import.
