using System;
using UnityEngine;

namespace Dotomata
{
    [RequireComponent(typeof(SpriteRenderer))]
    [DisallowMultipleComponent]
    public sealed class DotomataPlayer : MonoBehaviour
    {
        // Cosmetic timing must not advance the game's UnityEngine.Random sequence.
        static readonly System.Random BlinkRandom = new System.Random();
        // Unusual on purpose: Play adopts a child with this name, which must be the player's own.
        const string EyesName = "__DotomataEyes";

        public DotomataMotion motion;
        SpriteRenderer target;
        DotomataMotion.Clip clip;
        double started;
        DotomataMotion.Clip blink;
        SpriteRenderer eyes;
        double nextBlink;

        void OnEnable()
        {
            if (motion != null)
                Play("idle");
        }

        void OnDisable()
        {
            if (eyes != null)
                eyes.enabled = false;
        }

        void OnDestroy()
        {
            if (eyes == null)
                return;
            if (Application.isPlaying)
                Destroy(eyes.gameObject);
            else
                DestroyImmediate(eyes.gameObject);
        }

        public void Play(string action)
        {
            if (motion == null)
                throw new InvalidOperationException("Assign the imported Dotomata Motion first.");
            clip = motion.GetClip(action);
            started = Time.timeAsDouble;
            target = GetComponent<SpriteRenderer>();
            target.sprite = clip.frames[0];
            if (eyes == null)
            {
                // A copy made mid-blink (Instantiate) carries the child but not this reference.
                var child = transform.Find(EyesName);
                if (child != null)
                    eyes = child.GetComponent<SpriteRenderer>();
            }
            if (eyes != null)
                eyes.enabled = false;
            // Idle blinks with its own frame; other looping actions (walk, run, sit) get the eyes laid over them.
            blink = clip.playback == "loop" && action != "idle"
                ? Array.Find(motion.clips, c => c.name == "blink" && c.overlay != null)
                : null;
            if (blink != null)
                ScheduleBlink();
        }

        void ScheduleBlink() => nextBlink = Time.timeAsDouble + 2 + 3 * BlinkRandom.NextDouble();

        void Update()
        {
            if (clip == null)
                return;

            int index = (int)((Time.timeAsDouble - started) * 1000 / clip.frameMs);
            if (clip.playback == "loop")
                index %= clip.frames.Length;
            else if (index >= clip.frames.Length)
            {
                if (clip.playback == "hold")
                {
                    target.sprite = clip.frames[clip.frames.Length - 1];
                    clip = null;
                }
                else
                    Play("idle");
                return;
            }

            target.sprite = clip.frames[index];
            if (blink != null && Time.timeAsDouble >= nextBlink)
                UpdateBlink();
        }

        void UpdateBlink()
        {
            if ((Time.timeAsDouble - nextBlink) * 1000 >= blink.frameMs)
                ScheduleBlink();
            else
            {
                foreach (var position in blink.positions)
                {
                    if (position.frame == target.sprite)
                    {
                        ShowBlink(position.offset);
                        return;
                    }
                }
            }
            if (eyes != null)
                eyes.enabled = false;
        }

        void ShowBlink(Vector2 offset)
        {
            if (eyes == null)
            {
                eyes = new GameObject(EyesName).AddComponent<SpriteRenderer>();
                eyes.transform.SetParent(transform, false);
            }
            eyes.sprite = blink.overlay;
            eyes.gameObject.layer = gameObject.layer;
            eyes.color = target.color;
            eyes.sharedMaterial = target.sharedMaterial;
            eyes.sortingLayerID = target.sortingLayerID;
            eyes.sortingOrder = target.sortingOrder + 1;
            eyes.maskInteraction = target.maskInteraction;
            eyes.flipX = target.flipX;
            eyes.flipY = target.flipY;
            eyes.transform.localPosition = new Vector3(target.flipX ? -offset.x : offset.x, target.flipY ? -offset.y : offset.y, 0);
            eyes.enabled = target.enabled && !target.forceRenderingOff;
        }
    }
}
