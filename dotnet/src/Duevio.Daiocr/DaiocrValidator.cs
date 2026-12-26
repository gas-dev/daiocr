using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace Duevio.Daiocr
{
    public sealed class ValidationIssue
    {
        public ValidationIssue(string level, string path, string message) { Level = level; Path = path; Message = message; }
        /// <summary>"error" or "warning".</summary>
        public string Level { get; }
        public string Path { get; }
        public string Message { get; }
        public bool IsError => Level == "error";
        public override string ToString() => $"{Level.ToUpperInvariant()}{(Path.Length > 0 ? " at " + Path : "")}: {Message}";
    }

    /// <summary>Validates the rules of the specification that matter to readers and writers.</summary>
    /// <remarks>
    /// Covers the core structural rules and every rule a JSON Schema cannot express (registry, page coverage,
    /// unreadable fields, processing steps, file name). Missing or undefined keys (P2) are not visible after
    /// deserialization: for exhaustive schema validation, feed <see cref="DaiocrJson.SchemaFor"/>
    /// to a JSON Schema 2020-12 validator (see <see cref="ValidateFileStrict"/>), or use the Python validator (<c>daiocr validate</c>).
    /// </remarks>
    public static class DaiocrValidator
    {
        private static readonly string[] Categories =
            { "identity_document", "company_registry_extract", "other", "unknown", "multiple_documents" };
        private static readonly Regex Language = new Regex("^[a-z]{2}$");
        private static readonly Regex Country = new Regex("^[A-Z]{2}$");

        /// <summary>Validate a sidecar on disk. Malformed content never throws: it is reported as errors.</summary>
        public static IReadOnlyList<ValidationIssue> ValidateFile(string path, DocumentTypeRegistry? registry = null)
        {
            string sc = DaiocrFiles.SidecarPath(path);
            return ValidateText(File.ReadAllText(sc, Encoding.UTF8), registry, sc, "warning");
        }

        /// <summary>Strict validation: "no errors" means that every check was really made. A check that cannot run
        /// (version unknown to this library, legacy names that cannot be converted, no JSON Schema check) is an error.</summary>
        /// <param name="path">The original document or its sidecar.</param>
        /// <param name="schemaCheck">Runs a JSON Schema 2020-12 validator of your choice: receives the file and the official
        /// schema of its version (both JSON text) and returns one message per violation. This library has no schema
        /// validator of its own, so with <c>null</c> the result always has an error.</param>
        /// <param name="registry">Document type registry; the bundled one by default.</param>
        /// <param name="checkSource">Also require the original document to match <c>source.sha256</c>.</param>
        public static IReadOnlyList<ValidationIssue> ValidateFileStrict(string path, Func<string, string, IEnumerable<string>>? schemaCheck,
            DocumentTypeRegistry? registry = null, bool checkSource = false)
        {
            string sc = DaiocrFiles.SidecarPath(path);
            string json = File.ReadAllText(sc, Encoding.UTF8);
            var issues = new List<ValidationIssue>(ValidateText(json, registry, sc, "error"));

            JsonObject? root;
            try { root = JsonNode.Parse(json) as JsonObject; }
            catch (JsonException) { return issues; }      // already reported
            if (root == null) return issues;

            string? version = root["daiocr_version"] is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;
            if (version == null || !DaiocrMigration.SupportedVersions.Contains(version))
            {
                if (!issues.Any(i => i.IsError && i.Path == "daiocr_version"))
                    issues.Add(new ValidationIssue("error", "daiocr_version", "missing or unknown version; schema check skipped"));
            }
            else if (schemaCheck == null)
                issues.Add(new ValidationIssue("error", "", "JSON Schema check skipped: no schemaCheck given"));
            else
                issues.AddRange(schemaCheck(json, DaiocrJson.SchemaFor(version)).Select(m => new ValidationIssue("error", "", m)));

            if (checkSource)
            {
                var result = DaiocrFiles.VerifySource(sc);
                if (result != SourceVerification.Match)
                    issues.Add(new ValidationIssue("error", "source.sha256", result == SourceVerification.Mismatch
                        ? "the original document is not the file that was processed (mismatch)"
                        : $"original document not verified ({result.ToString().ToLowerInvariant()})"));
            }
            return issues;
        }

        private static IReadOnlyList<ValidationIssue> ValidateText(string json, DocumentTypeRegistry? registry, string sidecar, string skipped)
        {
            DaiocrDocument doc;
            try { doc = DaiocrJson.Parse(json); }
            catch (JsonException e) { return new[] { new ValidationIssue("error", "", "invalid JSON or wrong types: " + e.Message) }; }
            catch (NameNotConvertibleException e)
            {
                return new[] { new ValidationIssue(skipped, "", $"checks skipped, the file cannot be converted to {DaiocrMigration.CurrentVersion}: {e.Message}") };
            }
            catch (Exception e) { return new[] { Malformed(e) }; }
            return Validate(doc, registry, sidecar, skipped);
        }

        private static ValidationIssue Malformed(Exception e) =>
            new ValidationIssue("error", "", $"malformed content, checks not completed ({e.GetType().Name}: {e.Message})");

        /// <summary>Validate a loaded document. Malformed content never throws: it is reported as errors.</summary>
        public static IReadOnlyList<ValidationIssue> Validate(DaiocrDocument doc, DocumentTypeRegistry? registry = null, string? sidecarFile = null) =>
            Validate(doc, registry, sidecarFile, "warning");

        private static IReadOnlyList<ValidationIssue> Validate(DaiocrDocument doc, DocumentTypeRegistry? registry, string? sidecarFile, string skipped)
        {
            var issues = new List<ValidationIssue>();
            // nulls where the format has objects or lists: an invalid document, not a failure of the caller
            try { Check(doc, registry ?? DocumentTypeRegistry.Default, sidecarFile, skipped, issues); }
            catch (Exception e) { issues.Add(Malformed(e)); }
            return issues;
        }

        private static void Check(DaiocrDocument doc, DocumentTypeRegistry reg, string? sidecarFile, string skipped, List<ValidationIssue> issues)
        {
            void Error(string p, string m) => issues.Add(new ValidationIssue("error", p, m));
            void Warn(string p, string m) => issues.Add(new ValidationIssue("warning", p, m));

            // version
            if (doc.WasMigrated)
                Warn("daiocr_version", $"legacy version {doc.OriginalVersion}, converted in memory; convert the file with DaiocrMigration.MigrateFile (current: {DaiocrMigration.CurrentVersion})");
            else if (doc.DaiocrVersion != DaiocrMigration.CurrentVersion)
                issues.Add(new ValidationIssue(skipped, "daiocr_version", $"version '{doc.DaiocrVersion}' is not known to this library (newer?); reading leniently"));

            // structure
            if (string.IsNullOrEmpty(doc.Processing.GeneratedAt)) Error("processing.generated_at", "required");
            if (doc.Processing.Revision < 1) Error("processing.revision", "must be >= 1");
            if (!Language.IsMatch(doc.GeneratedLanguage ?? "")) Error("generated_language", "must be ISO 639-1 lowercase, e.g. 'it'");
            if ((doc.Summary ?? "").Length > 300) Error("summary", "longer than 300 characters");
            if (!Categories.Contains(doc.DocumentType.Category)) Warn("document_type.category", $"unknown category '{doc.DocumentType.Category}'");
            if (doc.DocumentType.Country != null && !Country.IsMatch(doc.DocumentType.Country)) Error("document_type.country", "must be ISO 3166-1 alpha-2 uppercase");
            if (doc.DocumentType.Confidence < 0 || doc.DocumentType.Confidence > 1) Error("document_type.confidence", "must be between 0 and 1");

            bool dataIsNull = !doc.Data.HasValue || doc.Data.Value.ValueKind == JsonValueKind.Null;
            if ((doc.Category == "other" || doc.Category == "unknown" || doc.Category == "multiple_documents") && !dataIsNull)
                Error("data", $"must be null for category '{doc.Category}'");

            for (int i = 0; i < doc.KeyEntities.Persons.Count; i++)
                if (string.IsNullOrWhiteSpace(doc.KeyEntities.Persons[i].FullName)) Error($"key_entities.persons[{i}].full_name", "required");
            for (int i = 0; i < doc.KeyEntities.Organizations.Count; i++)
                if (string.IsNullOrWhiteSpace(doc.KeyEntities.Organizations[i].Name)) Error($"key_entities.organizations[{i}].name", "required");

            // pages
            int pageCount = doc.Source.PageCount;
            if (doc.Pages.Count != pageCount) Error("pages", $"{doc.Pages.Count} page entries, source.page_count is {pageCount}");
            if (!doc.Pages.Select(p => p.Number).SequenceEqual(Enumerable.Range(1, doc.Pages.Count)))
                Error("pages", "page numbers must be 1, 2, 3… in order");

            // registry
            CheckType(doc.DocumentType, "document_type", reg, Error, Warn);
            for (int i = 0; i < doc.Documents.Count; i++)
                CheckType(doc.Documents[i].DocumentType, $"documents[{i}].document_type", reg, Error, Warn);

            // multiple documents
            if (doc.IsMultipleDocuments && doc.Documents.Count < 2) Error("documents", "multiple_documents needs at least 2 documents");
            if (!doc.IsMultipleDocuments && doc.Documents.Count > 0) Error("documents", "must be empty unless category is multiple_documents");
            if (doc.Documents.Count > 0)
            {
                var owner = new Dictionary<int, int>();
                for (int i = 0; i < doc.Documents.Count; i++)
                {
                    if (doc.Documents[i].Description.Length > 300) Error($"documents[{i}].description", "longer than 300 characters");
                    foreach (int n in doc.Documents[i].Pages)
                    {
                        if (owner.TryGetValue(n, out int prev)) Error($"documents[{i}].pages", $"page {n} already belongs to documents[{prev}]");
                        owner[n] = i;
                    }
                }
                var missing = Enumerable.Range(1, pageCount).Where(n => !owner.ContainsKey(n)).ToList();
                var extra = owner.Keys.Where(n => n < 1 || n > pageCount).OrderBy(n => n).ToList();
                if (missing.Count > 0) Error("documents", "pages not assigned to any document: " + string.Join(", ", missing));
                if (extra.Count > 0) Error("documents", "pages beyond page_count: " + string.Join(", ", extra));
            }

            // unreadable fields
            var root = DaiocrJson.ToElement(doc);
            foreach (var kv in doc.UnreadableFields)
            {
                if (kv.Value != "illegible" && kv.Value != "probably_illegible")
                    Error($"unreadable_fields.{kv.Key}", "value must be 'illegible' or 'probably_illegible'");
                var v = DaiocrJson.Navigate(root, kv.Key);
                if (v == null) Error($"unreadable_fields.{kv.Key}", "path does not exist in the document");
                else if (v.Value.ValueKind != JsonValueKind.Null) Error($"unreadable_fields.{kv.Key}", "field has a value; only null fields can be unreadable");
            }

            // entity pages
            void CheckPages(IEnumerable<int> pages, string path)
            {
                var bad = pages.Where(n => n < 1 || n > pageCount).ToList();
                if (bad.Count > 0) Error(path, "pages out of range: " + string.Join(", ", bad));
            }
            for (int i = 0; i < doc.KeyEntities.Persons.Count; i++) CheckPages(doc.KeyEntities.Persons[i].Pages, $"key_entities.persons[{i}].pages");
            for (int i = 0; i < doc.KeyEntities.Organizations.Count; i++) CheckPages(doc.KeyEntities.Organizations[i].Pages, $"key_entities.organizations[{i}].pages");

            // processing steps (SPEC §5.2.1)
            CheckSteps(doc, Error, Warn);

            // file name rule
            if (sidecarFile != null)
            {
                string expected = Path.GetFileName(sidecarFile);
                if (DaiocrFiles.IsSidecar(expected) && expected.Substring(0, expected.Length - DaiocrFiles.Suffix.Length) != doc.Source.FileName)
                    Error("source.file_name", $"'{doc.Source.FileName}' does not match the sidecar name '{expected}'");
            }
        }

        private static void CheckSteps(DaiocrDocument doc, Action<string, string> error, Action<string, string> warn)
        {
            bool Empty(string status) => status == "not_performed" || status == "failed";
            var validStatuses = new[] { "completed", "not_performed", "failed", "not_applicable", "unknown" };
            foreach (var name in ProcessingSteps.Names)
            {
                var st = doc.Step(name);
                string p = "processing.steps." + name;
                if (!validStatuses.Contains(st.Status)) error(p + ".status", $"unknown status '{st.Status}'");
                if (st.Status == "unknown" && !doc.WasMigrated) warn(p + ".status", "'unknown' is reserved for files converted from 0.1; new files must record the real status");
                if (st.Status != "completed" && st.CompletedAt != null) error(p + ".completed_at", "must be null unless the step is completed");
                if (st.Status == "failed" && string.IsNullOrEmpty(st.Message)) warn(p + ".message", "a failed step should explain why");
            }
            var s = doc.Processing.Steps;
            bool noProfile = doc.Category == "other" || doc.Category == "unknown" || doc.Category == "multiple_documents";
            bool dataNull = !doc.Data.HasValue || doc.Data.Value.ValueKind == JsonValueKind.Null;

            if (Empty(s.Ocr.Status) && doc.Pages.Any(pg => pg.Text != "")) error("pages", "ocr step is not completed, page texts must be empty");
            if (Empty(s.Classification.Status) || s.Classification.Status == "not_applicable")
            {
                if (doc.TypeId != 0 || doc.Category != "unknown") error("document_type", "classification step is not completed, type must be unknown (type_id 0)");
                if (s.Data.Status == "completed") error("processing.steps.data.status", "data cannot be completed without classification");
            }
            else
            {
                if (noProfile && s.Data.Status != "not_applicable" && s.Data.Status != "unknown")
                    error("processing.steps.data.status", $"category '{doc.Category}' has no data profile: data step must be 'not_applicable'");
                if (!noProfile && s.Data.Status == "not_applicable")
                    error("processing.steps.data.status", $"category '{doc.Category}' has a data profile: data step cannot be 'not_applicable'");
                if (!noProfile && s.Data.Status == "completed" && dataNull) error("data", "data step is completed but data is null");
            }
            if ((Empty(s.Data.Status) || s.Data.Status == "not_applicable") && !dataNull) error("data", "data step is not completed, data must be null");
            if (Empty(s.KeyEntities.Status) || s.KeyEntities.Status == "not_applicable")
                if (doc.KeyEntities.Persons.Count > 0 || doc.KeyEntities.Organizations.Count > 0)
                    error("key_entities", "key_entities step is not completed, lists must be empty");
            if (Empty(s.Summary.Status) || s.Summary.Status == "not_applicable")
            {
                if (doc.Summary != "") error("summary", "summary step is not completed, summary must be empty");
                if (doc.Documents.Any(d => d.Description != "")) error("documents", "summary step is not completed, descriptions must be empty");
            }
            else if (s.Summary.Status == "completed")
            {
                if (doc.Summary == "") error("summary", "summary step is completed but summary is empty");
                for (int i = 0; i < doc.Documents.Count; i++)
                    if (doc.Documents[i].Description == "") error($"documents[{i}].description", "required when the summary step is completed");
            }
        }

        private static void CheckType(DocumentType dt, string path, DocumentTypeRegistry reg, Action<string, string> error, Action<string, string> warn)
        {
            var entry = reg.Get(dt.TypeId);
            if (entry == null)
            {
                warn(path + ".type_id", $"type_id {dt.TypeId} is not in registry v{reg.RegistryVersion} (newer registry?); readers fall back on category/subtype");
                return;
            }
            if (entry.Category != dt.Category)
                error(path + ".type_id", $"type_id {dt.TypeId} is category '{entry.Category}', file says '{dt.Category}'");
            else if (dt.TypeId == DocumentTypeRegistry.OtherUnregistered)
            {
                if (reg.IsRegisteredSubtype(dt.Category, dt.Subtype))
                    error(path + ".type_id", $"subtype '{dt.Subtype}' is registered as {reg.TypeIdFor(dt.Category, dt.Subtype)}; use that ID instead of 9000");
            }
            else if (entry.Subtype != dt.Subtype)
                error(path + ".subtype", $"type_id {dt.TypeId} is subtype '{entry.Subtype}', file says '{dt.Subtype}'");
            if (entry.IsDeprecated)
                warn(path + ".type_id", $"type_id {dt.TypeId} is deprecated (replaced by {entry.ReplacedBy})");
        }
    }
}
