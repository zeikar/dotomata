using System;
using UnityEngine;

namespace Dotomata
{
    [RequireComponent(typeof(SpriteRenderer))]
    [DisallowMultipleComponent]
    public sealed class DotomataPlayer : MonoBehaviour
    {
        public DotomataMotion motion;
        SpriteRenderer target;
        DotomataMotion.Clip clip;
        double started;

        void OnEnable()
        {
            if (motion != null)
                Play("idle");
        }

        public void Play(string action)
        {
            if (motion == null)
                throw new InvalidOperationException("Assign the imported Dotomata Motion first.");
            clip = motion.GetClip(action);
            started = Time.timeAsDouble;
            target = GetComponent<SpriteRenderer>();
            target.sprite = clip.frames[0];
        }

        void Update()
        {
            if (clip == null)
                return;

            int index = (int)((Time.timeAsDouble - started) * 1000 / clip.frameMs);
            if (clip.name == "idle")
                index %= clip.frames.Length;
            else if (index >= clip.frames.Length)
            {
                if (clip.name == "down" || clip.name == "guard")
                {
                    target.sprite = clip.frames[clip.frames.Length - 1];
                    clip = null;
                }
                else
                    Play("idle");
                return;
            }

            target.sprite = clip.frames[index];
        }
    }
}
