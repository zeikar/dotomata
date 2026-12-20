using System;
using UnityEngine;

namespace Dotomata
{
    // Baked into the texture at import time. The player only needs the ordered sprite references.
    public sealed class DotomataMotion : ScriptableObject
    {
        [Serializable]
        public sealed class Clip
        {
            public string name;
            public int frameMs;
            public int strikeFrame;
            public Sprite[] frames;
        }

        public Clip[] clips;

        public Clip GetClip(string name) =>
            Array.Find(clips, c => c.name == name)
            ?? throw new ArgumentException($"'{this.name}' has no action '{name}'.", nameof(name));
    }
}
