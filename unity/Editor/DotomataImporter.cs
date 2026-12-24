using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.U2D.Sprites;
using UnityEngine;

namespace Dotomata.Editor
{
    sealed class DotomataImporter : AssetPostprocessor
    {
        const string Root = "Assets/Dotomata/";
        const string Sheet = "_sheet.png";
        const string Mask = "_mask.png";
        Table table;

        public override uint GetVersion() => 3;

        // JsonUtility maps the names in the exported motion JSON directly to these fields.
#pragma warning disable CS0649
        [Serializable] class Size { public int width, height; }
        [Serializable] class Point { public int x, y; }
        [Serializable] class Frame { public string name; public int x, y; }
        [Serializable] class Position { public string frame; public int x, y; }
        [Serializable] class Overlay
        {
            public int x, y, width, height;
            public Position[] positions;
        }
        [Serializable] class ActionData
        {
            public string name, playback;
            public int frame_ms, strike_frame;
            public Frame[] frames;
            public Overlay overlay;
        }
        [Serializable] class Table
        {
            public string sheet, mask;
            public Size sheet_size, cell;
            public Point foot;
            public ActionData[] actions;
        }
#pragma warning restore CS0649

        void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(Root, StringComparison.Ordinal))
                return;
            bool isSheet = assetPath.EndsWith(Sheet, StringComparison.Ordinal);
            if (!isSheet && !assetPath.EndsWith(Mask, StringComparison.Ordinal))
                return;

            string suffix = isSheet ? Sheet : Mask;
            string path = assetPath.Substring(0, assetPath.Length - suffix.Length) + "_motion.json";
            context.DependsOnSourceAsset(path);
            if (!File.Exists(path))
            {
                context.LogImportWarning($"Missing '{path}'. Add it beside the PNG and reimport.");
                return;
            }

            Table data;
            try
            {
                data = JsonUtility.FromJson<Table>(File.ReadAllText(path));
            }
            catch (ArgumentException e)
            {
                context.LogImportError($"Cannot read '{path}': {e.Message}");
                return;
            }
            if (data != null && !isSheet && string.IsNullOrEmpty(data.mask))
            {
                context.LogImportWarning($"'{path}' lists no mask, so '{assetPath}' is imported as a plain texture.");
                return;
            }
            if (data == null || (isSheet ? data.sheet : data.mask) != Path.GetFileName(assetPath))
            {
                context.LogImportError($"'{path}' does not describe '{assetPath}'.");
                return;
            }
            var importer = (TextureImporter)assetImporter;
            importer.GetSourceTextureWidthAndHeight(out int width, out int height);
            if (data.sheet_size?.width != width || data.sheet_size.height != height)
            {
                context.LogImportError($"'{assetPath}' is {width}x{height}. Check sheet_size in '{path}'.");
                return;
            }
            var rects = Slice(data, path, isSheet, out string error);
            if (error != null)
            {
                context.LogImportError(error);
                return;
            }

            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Multiple;
            importer.spritePixelsPerUnit = 100;
            importer.filterMode = FilterMode.Point;
            importer.wrapMode = TextureWrapMode.Clamp;
            importer.mipmapEnabled = false;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            importer.alphaIsTransparency = true;
            importer.maxTextureSize = Math.Max(importer.maxTextureSize, Mathf.NextPowerOfTwo(Math.Max(width, height)));
            var settings = new TextureImporterSettings();
            importer.ReadTextureSettings(settings);
            settings.spriteMeshType = SpriteMeshType.FullRect;
            settings.spriteGenerateFallbackPhysicsShape = false;
            importer.SetTextureSettings(settings);

            var factories = new SpriteDataProviderFactories();
            factories.Init();
            var provider = factories.GetSpriteEditorDataProviderFromObject(importer);
            provider.InitSpriteEditorDataProvider();
            provider.SetSpriteRects(rects);
            provider.GetDataProvider<ISpriteNameFileIdDataProvider>()
                .SetNameFileIdPairs(rects.Select(r => new SpriteNameFileIdPair(r.name, r.spriteID)));
            provider.Apply();
            table = data;
        }

        static string OverlayName(ActionData action) => action.frames[0].name + "_overlay";

        // Older motion files have no playback field; players then went by these names.
        static string LegacyPlayback(string name) =>
            name == "idle" || name == "walk" || name == "run" || name == "sit" ? "loop"
            : name == "down" || name == "guard" || name == "cheer" ? "hold" : "once";

        SpriteRect[] Slice(Table data, string path, bool isSheet, out string error)
        {
            error = null;
            var cell = data.cell;
            var foot = data.foot;
            if (cell == null || foot == null || foot.x < 0 || foot.x >= cell.width || foot.y < 0 || foot.y >= cell.height)
                error = $"Invalid cell or foot in '{path}'.";
            else if (data.actions == null || !data.actions.Any(a => a?.name == "idle"))
                error = $"No idle action in '{path}'.";
            if (error != null)
                return null;

            // The bottom of the foot row is on the ground. JSON counts rows from the top.
            var pivot = new Vector2((float)foot.x / cell.width, (float)(cell.height - 1 - foot.y) / cell.height);
            var names = new HashSet<string>();
            var rects = new Dictionary<string, SpriteRect>();
            void Add(string name, int x, int y, int width, int height, Vector2 origin)
            {
                rects.Add(name, new SpriteRect
                {
                    name = name,
                    rect = new Rect(x, data.sheet_size.height - y - height, width, height),
                    alignment = SpriteAlignment.Custom,
                    pivot = origin,
                    // Preserve references if the same frame moves to another row on rebuild.
                    spriteID = new GUID(Hash128.Compute(Path.GetFileName(assetPath) + "/" + name).ToString())
                });
            }
            foreach (var action in data.actions)
            {
                if (string.IsNullOrEmpty(action?.name) || !names.Add(action.name) || action.frame_ms <= 0 ||
                    action.frames == null || action.frames.Length == 0 ||
                    action.strike_frame < -1 || action.strike_frame >= action.frames.Length ||
                    !(string.IsNullOrEmpty(action.playback) || action.playback == "loop" ||
                      action.playback == "hold" || action.playback == "once"))
                {
                    error = $"Invalid or duplicate action in '{path}'.";
                    return null;
                }
                foreach (var frame in action.frames)
                {
                    if (string.IsNullOrEmpty(frame?.name) || rects.ContainsKey(frame.name) ||
                        frame.x < 0 || frame.x > data.sheet_size.width - cell.width ||
                        frame.y < 0 || frame.y > data.sheet_size.height - cell.height)
                    {
                        error = $"Invalid frame in '{path}' for '{action.name}'.";
                        return null;
                    }
                    Add(frame.name, frame.x, frame.y, cell.width, cell.height, pivot);
                }
            }
            var frames = new HashSet<string>(rects.Keys);
            foreach (var action in data.actions)
            {
                var crop = action.overlay;
                // JsonUtility can create a zero-filled object for a missing nested field.
                if (!isSheet || crop == null || (crop.width == 0 && crop.height == 0
                    && crop.x == 0 && crop.y == 0 && !(crop.positions?.Length > 0)))
                {
                    action.overlay = null;
                    continue;
                }
                bool Fits(int x, int y) => x >= 0 && x <= cell.width - crop.width
                    && y >= 0 && y <= cell.height - crop.height;
                var targets = new HashSet<string>();
                if (action.frames.Length != 1 || crop.width <= 0 || crop.height <= 0 || !Fits(crop.x, crop.y)
                    || rects.ContainsKey(OverlayName(action)) || crop.positions == null || crop.positions.Length == 0
                    || crop.positions.Any(p => p == null || !frames.Contains(p.frame) || !targets.Add(p.frame) || !Fits(p.x, p.y)))
                {
                    error = $"Invalid overlay in '{path}' for '{action.name}'.";
                    return null;
                }
                var source = action.frames[0];
                Add(OverlayName(action), source.x + crop.x, source.y + crop.y, crop.width, crop.height, Vector2.up);
            }
            return rects.Values.ToArray();
        }

        void OnPostprocessSprites(Texture2D texture, Sprite[] sprites)
        {
            if (table == null)
                return;
            var byName = sprites.ToDictionary(s => s.name);
            var motion = ScriptableObject.CreateInstance<DotomataMotion>();
            motion.name = Path.GetFileNameWithoutExtension(assetPath);
            motion.clips = table.actions.Select(action => new DotomataMotion.Clip
            {
                name = action.name,
                frameMs = action.frame_ms,
                strikeFrame = action.strike_frame,
                playback = string.IsNullOrEmpty(action.playback) ? LegacyPlayback(action.name) : action.playback,
                frames = action.frames.Select(f => byName[f.name]).ToArray()
            }).ToArray();
            foreach (var action in table.actions)
            {
                if (action.overlay == null)
                    continue;
                var clip = motion.GetClip(action.name);
                clip.overlay = byName[OverlayName(action)];
                clip.positions = action.overlay.positions.Select(p => new DotomataMotion.Placement
                {
                    frame = byName[p.frame],
                    offset = new Vector2(p.x - table.foot.x, table.foot.y + 1 - p.y) / clip.overlay.pixelsPerUnit
                }).ToArray();
            }
            context.AddObjectToAsset("dotomata-motion", motion);
        }

        const string CreateMenu = "Assets/dotomata/Create Player";

        static DotomataMotion SelectedMotion()
        {
            // Selecting a frame under the sheet should also select its motion table.
            string path = AssetDatabase.GetAssetPath(Selection.activeObject);
            return !string.IsNullOrEmpty(path) && path.StartsWith(Root, StringComparison.Ordinal)
                ? AssetDatabase.LoadAssetAtPath<DotomataMotion>(path) : null;
        }

        [MenuItem(CreateMenu, true)]
        static bool CanCreatePlayer() => SelectedMotion() != null;

        [MenuItem(CreateMenu)]
        static void CreatePlayer()
        {
            var motion = SelectedMotion();
            var player = new GameObject(motion.name).AddComponent<DotomataPlayer>();
            player.motion = motion;
            player.Play("idle");
            Undo.RegisterCreatedObjectUndo(player.gameObject, "Create dotomata player");
            Selection.activeGameObject = player.gameObject;
        }
    }
}
