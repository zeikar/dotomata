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

        public override uint GetVersion() => 1;

        // JsonUtility maps the names in the exported motion JSON directly to these fields.
#pragma warning disable CS0649
        [Serializable] class Size { public int width, height; }
        [Serializable] class Point { public int x, y; }
        [Serializable] class Frame { public string name; public int x, y; }
        [Serializable] class ActionData
        {
            public string name;
            public int frame_ms, strike_frame;
            public Frame[] frames;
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
            var rects = Slice(data, path, out string error);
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

        SpriteRect[] Slice(Table data, string path, out string error)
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
            foreach (var action in data.actions)
            {
                if (string.IsNullOrEmpty(action?.name) || !names.Add(action.name) || action.frame_ms <= 0 ||
                    action.frames == null || action.frames.Length == 0 ||
                    action.strike_frame < -1 || action.strike_frame >= action.frames.Length)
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
                    rects.Add(frame.name, new SpriteRect
                    {
                        name = frame.name,
                        rect = new Rect(frame.x, data.sheet_size.height - frame.y - cell.height, cell.width, cell.height),
                        alignment = SpriteAlignment.Custom,
                        pivot = pivot,
                        // Preserve references if the same frame moves to another row on rebuild.
                        spriteID = new GUID(Hash128.Compute(Path.GetFileName(assetPath) + "/" + frame.name).ToString())
                    });
                }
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
                frames = action.frames.Select(f => byName[f.name]).ToArray()
            }).ToArray();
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
