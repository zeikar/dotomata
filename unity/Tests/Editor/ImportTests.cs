using System.IO;
using System.Text.RegularExpressions;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.TestTools;

namespace Dotomata.Tests
{
    public class ImportTests
    {
        const string Table = @"{
          ""sheet"":""test_sheet.png"", ""mask"":""test_mask.png"",
          ""sheet_size"":{""width"":16,""height"":16}, ""cell"":{""width"":8,""height"":8},
          ""foot"":{""x"":3,""y"":6},
          ""actions"":[
            {""name"":""idle"",""frame_ms"":200,""strike_frame"":-1,
             ""frames"":[{""name"":""test_idle_0"",""x"":0,""y"":0}]},
            {""name"":""blink"",""frame_ms"":120,""strike_frame"":-1,
             ""frames"":[{""name"":""test_blink_0"",""x"":8,""y"":8}]}
          ]}";

        const string Root = "Assets/Dotomata";
        const string Overlay = @"""overlay"":{""x"":2,""y"":3,""width"":3,""height"":2,
            ""positions"":[{""frame"":""test_idle_0"",""x"":4,""y"":2}]},";
        string dir;
        bool createdRoot;

        [SetUp]
        public void CreateFolder()
        {
            createdRoot = !Directory.Exists(Root);
            dir = Root + "/" + GUID.Generate();
            Directory.CreateDirectory(dir);
        }

        // Leave no empty Assets/Dotomata behind in a project that did not have one.
        [TearDown]
        public void DeleteFolder() => AssetDatabase.DeleteAsset(createdRoot ? Root : dir);

        void Import(string table, params string[] pngs)
        {
            // Importing the JSON first imports each PNG once, so each log appears once.
            File.WriteAllText(dir + "/test_motion.json", table);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            var texture = new Texture2D(16, 16);
            try
            {
                foreach (string png in pngs)
                    File.WriteAllBytes(dir + "/" + png, texture.EncodeToPNG());
            }
            finally
            {
                Object.DestroyImmediate(texture);
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }

        [Test]
        public void SheetAndMaskFollowJsonChangesAndPreserveReferences()
        {
            string motionPath = dir + "/test_motion.json";
            Import(Table, "test_sheet.png", "test_mask.png");

            foreach (string path in new[] { dir + "/test_sheet.png", dir + "/test_mask.png" })
            {
                var importer = (TextureImporter)AssetImporter.GetAtPath(path);
                Assert.That(importer.filterMode, Is.EqualTo(FilterMode.Point));
                Assert.That(importer.mipmapEnabled, Is.False);
                Assert.That(importer.textureCompression, Is.EqualTo(TextureImporterCompression.Uncompressed));
                var set = AssetDatabase.LoadAssetAtPath<DotomataMotion>(path);
                Assert.That(set.GetClip("idle").frames[0].rect, Is.EqualTo(new Rect(0, 8, 8, 8)));
                var blink = set.GetClip("blink");
                Assert.That(blink.frameMs, Is.EqualTo(120));
                Assert.That(blink.overlay, Is.Null);
                Assert.That(blink.frames[0].pivot, Is.EqualTo(new Vector2(3, 1)));
                Assert.That(blink.frames[0].rect, Is.EqualTo(new Rect(8, 0, 8, 8)));
            }

            string sheet = dir + "/test_sheet.png";
            var before = AssetDatabase.LoadAssetAtPath<DotomataMotion>(sheet);
            var id = GlobalObjectId.GetGlobalObjectIdSlow(before.GetClip("blink").frames[0]);
            File.WriteAllText(motionPath, Table.Replace("120", "90").Replace("\"x\":8", "\"x\":0"));
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            var changed = AssetDatabase.LoadAssetAtPath<DotomataMotion>(sheet).GetClip("blink");
            Assert.That(changed.frameMs, Is.EqualTo(90));
            Assert.That(changed.frames[0].rect, Is.EqualTo(new Rect(0, 0, 8, 8)));
            Assert.That(GlobalObjectId.GetGlobalObjectIdSlow(changed.frames[0]), Is.EqualTo(id));
        }

        [Test]
        public void OverlayUsesCellLocalCoordinatesAndKeepsTheFullPose()
        {
            Import(Table.Replace(@"""frame_ms"":120", Overlay + @"""frame_ms"":120"), "test_sheet.png", "test_mask.png");
            var motion = AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_sheet.png");
            var blink = motion.GetClip("blink");
            Assert.That(blink.frames[0].rect, Is.EqualTo(new Rect(8, 0, 8, 8)));
            Assert.That(blink.overlay.rect, Is.EqualTo(new Rect(10, 3, 3, 2)));
            Assert.That(blink.overlay.pivot, Is.EqualTo(new Vector2(0, 2)));
            Assert.That(blink.positions[0].frame, Is.SameAs(motion.GetClip("idle").frames[0]));
            Assert.That(blink.positions[0].offset, Is.EqualTo(new Vector2(1, 5) / 100f));
            var mask = AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_mask.png");
            Assert.That(mask.GetClip("blink").overlay, Is.Null);
        }

        [Test]
        public void OutOfBoundsOverlayIsRejected()
        {
            LogAssert.Expect(LogType.Error, new Regex("Invalid overlay in '.*test_motion.json' for 'blink'"));
            var bad = Overlay.Replace(@"""x"":4", @"""x"":6");
            Import(Table.Replace(@"""frame_ms"":120", bad + @"""frame_ms"":120"), "test_sheet.png");
            Assert.That(AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_sheet.png"), Is.Null);
        }

        [Test]
        public void PlaybackComesFromTheTableOrTheOlderNames()
        {
            Import(Table.Replace(@"""name"":""blink"",", @"""name"":""blink"",""playback"":""hold"","), "test_sheet.png");
            var motion = AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_sheet.png");
            Assert.That(motion.GetClip("blink").playback, Is.EqualTo("hold"));
            // No playback field (an older motion file): idle still loops.
            Assert.That(motion.GetClip("idle").playback, Is.EqualTo("loop"));
        }

        [Test]
        public void UnknownPlaybackIsRejected()
        {
            LogAssert.Expect(LogType.Error, new Regex("Invalid or duplicate action in '.*test_motion.json'"));
            Import(Table.Replace(@"""name"":""blink"",", @"""name"":""blink"",""playback"":""bounce"","), "test_sheet.png");
            Assert.That(AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_sheet.png"), Is.Null);
        }

        [Test]
        public void InvalidTableLogsAnImportError()
        {
            LogAssert.Expect(LogType.Error, new Regex("No idle action in '.*test_motion.json'"));
            Import(Table.Replace("\"idle\"", "\"rest\""), "test_sheet.png");
            Assert.That(AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_sheet.png"), Is.Null);
        }

        [Test]
        public void MaskWithoutTableEntryStaysAPlainTexture()
        {
            LogAssert.Expect(LogType.Warning, new Regex("lists no mask"));
            Import(Table.Replace("\"mask\":\"test_mask.png\",", ""), "test_sheet.png", "test_mask.png");
            Assert.That(AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_sheet.png"), Is.Not.Null);
            Assert.That(AssetDatabase.LoadAssetAtPath<DotomataMotion>(dir + "/test_mask.png"), Is.Null);
        }
    }
}
