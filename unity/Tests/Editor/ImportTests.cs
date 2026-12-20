using System.IO;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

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

        [Test]
        public void SheetAndMaskFollowJsonChangesAndPreserveReferences()
        {
            string dir = "Assets/Dotomata/" + GUID.Generate();
            string motionPath = dir + "/test_motion.json";
            var texture = new Texture2D(16, 16);
            Directory.CreateDirectory(dir);
            try
            {
                File.WriteAllText(motionPath, Table);
                var png = texture.EncodeToPNG();
                File.WriteAllBytes(dir + "/test_sheet.png", png);
                File.WriteAllBytes(dir + "/test_mask.png", png);
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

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
            finally
            {
                Object.DestroyImmediate(texture);
                AssetDatabase.DeleteAsset(dir);
            }
        }
    }
}
