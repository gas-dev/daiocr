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
    /// Field-by-field analysis: docs/compatibility/0.1-to-0.2.md, 0.2-to-0.3.md, 0.3-to-0.4.md.
    /// </summary>
    public static class DaiocrMigration
    {
        public const string CurrentVersion = "0.4";
        public static readonly IReadOnlyList<string> SupportedVersions = new[] { "0.1", "0.2", "0.3", "0.4" };
        public const string MigrationNote = "Converted from daiocr 0.1: step status not recorded in the original file";
        private static readonly string[] NoProfileCategories = { "other", "unknown", "multiple_documents" };

        /// <summary>Return a converted copy of <paramref name="document"/> at the current version.</summary>
        public static JsonObject Migrate(JsonObject document)
        {
            var doc = (JsonObject)document.DeepClone();
            string? version = (string?)doc["daiocr_version"];
            if (version == CurrentVersion) return doc;
            if (version == "0.1") { doc = From01(doc); version = "0.2"; }
            if (version == "0.2") { doc = From02(doc); version = "0.3"; }
            if (version == "0.3") return From03(doc);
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

        private static readonly string[] PartyPersonKeys =
            { "full_name", "given_names", "surname", "birth_date", "birth_place", "birth_country", "nationalities", "residence", "identifiers" };

        private static JsonNode? PartyPerson(JsonNode? node)
        {
            if (node is not JsonObject person) return node?.DeepClone();
            var output = new JsonObject();
            foreach (var key in PartyPersonKeys)
                output[key] = key == "nationalities" || key == "identifiers"
                    ? (person[key] is JsonArray a ? a.DeepClone() : new JsonArray())
                    : person[key]?.DeepClone();
            return output;
        }

        /// <summary>0.4 adds the AMLR data (Regulation (EU) 2024/1624, Art. 22(1) and 62(1)). New fields are null or empty;
        /// officers with the role beneficial_owner are also listed in beneficial_owners, with the same person data only.</summary>
        /// <summary>0.4: plain names and original_name (SPEC 8.5) on top of the AMLR fields.</summary>
        private static JsonObject From03(JsonObject d) => DaiocrNames.PlainNames(From03Fields(d));

        private static JsonObject From03Fields(JsonObject d)
        {
            d["daiocr_version"] = "0.4";
            // 0.3 had no reason: unknown, never derived from the message
            if (d["warnings"] is JsonArray warnings)
                foreach (var warning in warnings.OfType<JsonObject>())
                    if (!warning.ContainsKey("reason")) warning["reason"] = null;
            if (d["data"] is not JsonObject data) return d;
            if (data["holder"] is JsonObject holder && !holder.ContainsKey("protection_status")) holder["protection_status"] = null;
            if (data["company"] is not JsonObject company) return d;
            Fill(company, "country_of_incorporation", "entity_kind");
            var owners = new JsonArray();
            if (data["officers"] is JsonArray officers)
                foreach (var officer in officers.OfType<JsonObject>())
                {
                    officer["person"] = PartyPerson(officer["person"]);
                    Fill(officer, "nominee");
                    bool owner = officer["roles"] is JsonArray roles && roles.Any(r => (string?)r == "beneficial_owner");
                    if (owner && officer["person"] is JsonObject p)
                        owners.Add(new JsonObject
                        {
                            ["person"] = p.DeepClone(),
                            ["interest"] = new JsonObject { ["kind"] = null, ["percentage"] = null, ["description"] = null },
                            ["since"] = null,
                        });
                }
            if (data["shareholders"] is JsonArray holders)
                foreach (var item in holders.OfType<JsonObject>()) Fill(item, "nominee");
            var rebuilt = new JsonObject();
            foreach (var key in data.Select(p => p.Key).ToList())
            {
                var value = data[key];
                data.Remove(key);
                if (key == "additional_fields" && !rebuilt.ContainsKey("beneficial_owners"))
                {
                    rebuilt["beneficial_owners"] = owners;
                    rebuilt["ownership_structure"] = new JsonArray();
                }
                rebuilt[key] = value;
            }
            if (!rebuilt.ContainsKey("beneficial_owners")) rebuilt["beneficial_owners"] = owners;
            if (!rebuilt.ContainsKey("ownership_structure")) rebuilt["ownership_structure"] = new JsonArray();
            d["data"] = rebuilt;
            return d;
        }
    }
}
