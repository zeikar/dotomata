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
