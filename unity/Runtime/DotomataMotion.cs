using System;
using UnityEngine;

namespace Dotomata
{
    // Baked into the texture at import time. The player only needs the ordered sprite references.
    public sealed class DotomataMotion : ScriptableObject
    {
        [Serializable]
        public sealed class Placement
        {
            public Sprite frame;
            public Vector2 offset;
        }

        [Serializable]
        public sealed class Clip
        {
            public string name;
            // "loop", "hold" (stay on the last frame) or "once" (then back to idle).
            public string playback;
            public int frameMs;
            public int strikeFrame;
            public Sprite[] frames;
            public Sprite overlay;
            public Placement[] positions;
        }

        public Clip[] clips;

        public Clip GetClip(string name) =>
            Array.Find(clips, c => c.name == name)
            ?? throw new ArgumentException($"'{this.name}' has no action '{name}'.", nameof(name));
    }
}
