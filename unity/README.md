# Play a dotomata sprite in Unity

This Unity 6 package imports a sprite sheet and its motion table. A `DotomataPlayer` changes the sprite on a `SpriteRenderer` at the times in the table. You can use it without an Animator, Python or an image generator.

## Install

In Unity's Package Manager, open **+ → Install package from git URL** and paste the following [Git dependency](https://docs.unity3d.com/6000.0/Documentation/Manual/upm-ui-giturl.html).

```text
https://github.com/zeikar/dotomata.git?path=/unity
```

For a local checkout use **Install package from disk** and choose `unity/package.json`. The package includes the 2D Sprite dependency. If your game uses assembly definitions, reference `Dotomata.Runtime`.

## Create a player

1. Copy the [Dewdrop sample](https://github.com/zeikar/dotomata/tree/main/examples/dewdrop) into your project's `Assets/Dotomata/dewdrop/`. For your own unit, copy the matching files from `build/sprites/<id>/`. Keep their names and put the JSON beside the PNG.
2. Select `dewdrop_sheet.png` in the Project window and choose **Assets → dotomata → Create Player**. This adds a GameObject at the origin with the first idle frame visible. Save the scene.
3. Press Play. The slime should breathe in a loop. If it looks tiny, try an orthographic camera at `(0, 0, -10)` with Size `0.3`. Dewdrop is only 15 pixels tall.

```text
Assets/Dotomata/dewdrop/
  dewdrop_motion.json
  dewdrop_sheet.png
  dewdrop_mask.png       optional, for a separate white silhouette
```

To try [Penny](https://github.com/zeikar/dotomata/tree/main/examples/penny), copy her files into `Assets/Dotomata/penny/` and run **Create Player** on `penny_sheet.png`. She's 80 pixels tall, so try an orthographic Size of `1`. Use `Play("guard")` to raise her shield and `Play("idle")` to lower it.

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

`Play` starts the named action immediately. `idle` loops. `down` and `guard` hold the last frame until the next call. Other actions, including `attack`, `hit` and optional `blink`, play once and return to idle. Use the names present in your JSON.

For hit timing, read `player.motion.GetClip("attack")`. The strike starts at `strikeFrame * frameMs` milliseconds from the start of the action. A strike frame of `-1` means there is no strike.

## Blink during idle

The [web demo](https://zeikar.dev/dotomata/#penny) schedules blinks automatically. In Unity, let your game decide when it's safe to blink. Add this coroutine to your component and call `StartCoroutine(nameof(BlinkWhileIdle))` on entering idle. Call `StopCoroutine(nameof(BlinkWhileIdle))` on leaving idle so a blink can't interrupt an attack or guard.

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

Both samples play `blink` for 120 ms and then restart `idle`.

## Rebuild

Replace the PNG and JSON in place and keep Unity's `.meta` files. The importer tracks the JSON and keeps frame references stable by filename and frame name. The player uses the table's frame order even if the rows move. It slices equally sized cells with a pivot at the [foot point](https://github.com/zeikar/dotomata/blob/main/docs/sprites.md#the-motion-json). Every import also sets 100 pixels per unit, point filtering, clamped wrapping, no mipmaps, no compression and full-rect sprite meshes, so changes to those settings in the Inspector are overwritten on the next import.
