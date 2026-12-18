using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json.Nodes;

namespace Duevio.Daiocr
{
    /// <summary>
    /// Conversion of older .daiocr versions to the current one. Deterministic and never invents data:
    /// what the older version did not record becomes "unknown" (step status) or null (new fields).
    /// Field-by-field analysis: docs/compatibility/0.1-to-0.2.md, docs/compatibility/0.2-to-0.3.md.
    /// </summary>
    public static class DaiocrMigration
    {
        public const string CurrentVersion = "0.3";
        public static readonly IReadOnlyList<string> SupportedVersions = new[] { "0.1", "0.2", "0.3" };
        public const string MigrationNote = "Converted from daiocr 0.1: step status not recorded in the original file";
        private static readonly string[] NoProfileCategories = { "other", "unknown", "multiple_documents" };

        /// <summary>Return a converted copy of <paramref name="document"/> at the current version.</summary>
        public static JsonObject Migrate(JsonObject document)
        {
            var doc = (JsonObject)document.DeepClone();
            string? version = (string?)doc["daiocr_version"];
            if (version == CurrentVersion) return doc;
            if (version == "0.1") { doc = From01(doc); version = "0.2"; }
            if (version == "0.2") return From02(doc);
            throw new NotSupportedException($"cannot convert daiocr '{version}' to {CurrentVersion}");
        }

        /// <summary>Convert a sidecar on disk; the previous content is kept as .daiocr.oldN and revision grows by one.</summary>
        /// <returns>The written path, or null if the file was already current (or <paramref name="dryRun"/>).</returns>
        public static string? MigrateFile(string path, bool keepHistory = true, bool dryRun = false)
        {
            string sc = DaiocrFiles.SidecarPath(path);
            var node = JsonNode.Parse(File.ReadAllText(sc, Encoding.UTF8)) as JsonObject
                       ?? throw new InvalidDataException("not a JSON object: " + sc);
            if ((string?)node["daiocr_version"] == CurrentVersion || dryRun) return null;
            var converted = Migrate(node);
            return DaiocrFiles.Save(converted.ToJsonString(DaiocrJson.Options), DaiocrFiles.OriginalPath(sc), keepHistory);
        }

        private static JsonObject Step(string status, JsonNode? engine = null, string? message = null) => new JsonObject
        {
            ["status"] = status,
            ["engine"] = engine?.DeepClone(),
            ["completed_at"] = null,
            ["fallback_from"] = null,
            ["message"] = message,
        };

        private static void Fill(JsonObject? obj, params string[] keys)
        {
            if (obj == null) return;
            foreach (var k in keys) if (!obj.ContainsKey(k)) obj[k] = null;
        }

        /// <summary>0.3 adds document subtypes and data.document.mrz_check, computed from the MRZ already in the file.</summary>
        private static JsonObject From02(JsonObject d)
        {
            d["daiocr_version"] = "0.3";
            if ((string?)d["document_type"]?["category"] == "identity_document"
                && d["data"] is JsonObject data && data["document"] is JsonObject document)
            {
                string? mrz = document["mrz"] is JsonValue m && m.TryGetValue<string>(out var s) ? s : null;
                var check = DaiocrMrz.Check(mrz, document, data["holder"] as JsonObject);
                var ordered = new JsonObject();
                foreach (var key in document.Select(p => p.Key).ToList())
                {
                    var value = document[key];
                    document.Remove(key);
                    ordered[key] = value;
                    if (key == "mrz") ordered["mrz_check"] = check;
                }
                if (!ordered.ContainsKey("mrz_check")) ordered["mrz_check"] = check;
                data["document"] = ordered;
            }
            return d;
        }

        private static JsonObject From01(JsonObject d)
        {
            d["daiocr_version"] = "0.2";

            // processing: ocr_engine / ai_engine -> steps
            var proc = d["processing"] as JsonObject ?? new JsonObject();
            JsonNode? ocr = proc["ocr_engine"], ai = proc["ai_engine"];
            string? category = (string?)d["document_type"]?["category"];
            var steps = new JsonObject
            {
                ["ocr"] = Step("unknown", ocr, MigrationNote),
                ["classification"] = Step("unknown", ai, MigrationNote),
                ["summary"] = Step("unknown", ai, MigrationNote),
                ["key_entities"] = Step("unknown", ai, MigrationNote),
                ["data"] = NoProfileCategories.Contains(category) ? Step("not_applicable") : Step("unknown", ai, MigrationNote),
            };
            d["processing"] = new JsonObject
            {
                ["generated_at"] = proc["generated_at"]?.DeepClone(),
                ["revision"] = proc["revision"]?.DeepClone() ?? 1,
                ["producer"] = proc["producer"]?.DeepClone(),
                ["steps"] = steps,
                ["detected_languages"] = proc["detected_languages"]?.DeepClone() ?? new JsonArray(),
            };

            // pages
            if (d["pages"] is JsonArray pages)
                foreach (var p in pages.OfType<JsonObject>()) Fill(p, "confidence", "language");

            // warnings: strings -> NOTE objects; field mandatory
            var warnings = new JsonArray();
            if (d["warnings"] is JsonArray ws)
                foreach (var w in ws)
                {
                    if (w is JsonValue v && v.TryGetValue(out string? text))
                        warnings.Add(new JsonObject { ["code"] = "NOTE", ["message"] = text, ["field"] = null });
                    else if (w is JsonObject o)
                        warnings.Add(new JsonObject
                        {
                            ["code"] = (string?)o["code"] ?? "NOTE",
                            ["message"] = (string?)o["message"] ?? "",
                            ["field"] = o["field"]?.DeepClone(),
                        });
                }
            d["warnings"] = warnings;

            // data profiles
            if (d["data"] is JsonObject data)
            {
                if (data["document"]?["driving_categories"] is JsonArray cats)
                    foreach (var c in cats.OfType<JsonObject>()) Fill(c, "issue_date", "expiry_date");
                if (data["company"] is JsonObject company)
                {
                    if (company["activity_codes"] is JsonArray codes)
                        foreach (var c in codes.OfType<JsonObject>()) Fill(c, "description");
                    Fill(company["share_capital"] as JsonObject, "amount", "paid_in", "currency");
                    if (!(company["contacts"] is JsonObject)) company["contacts"] = new JsonObject();
                    Fill((JsonObject)company["contacts"]!, "email", "certified_email", "phone", "website");
                }
                if (data["officers"] is JsonArray officers)
                    foreach (var o in officers.OfType<JsonObject>())
                        if (o["person"] is JsonObject person)
                        {
                            Fill(person, "birth_date");
                            if (!person.ContainsKey("identifiers")) person["identifiers"] = new JsonArray();
                        }
            }
            return d;
        }
    }
}
