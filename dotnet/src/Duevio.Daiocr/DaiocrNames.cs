using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace Duevio.Daiocr
{
    /// <summary>A printed name the DAIOCR table cannot turn into the plain form (e.g. Chinese characters).</summary>
    public sealed class NameNotConvertibleException : FormatException
    {
        public NameNotConvertibleException(string message) : base(message) { }
    }

    /// <summary>Plain names (DAIOCR 0.4, SPEC §8.5): surname, given_names, full_name and name hold only A-Z and spaces
    /// (organization names also 0-9), like the MRZ; the name as printed goes in original_name when it has any other
    /// character. Same table and steps as the Python library (registry/name-transliteration.json).</summary>
    public static class DaiocrNames
    {
        private static readonly Regex PersonPlain = new Regex("^[A-Za-z ]+$", RegexOptions.CultureInvariant);
        private static readonly Regex OrganizationPlain = new Regex("^[A-Za-z0-9 ]+$", RegexOptions.CultureInvariant);
        private static readonly string[] PersonKeys = { "full_name", "given_names", "surname" };
        private static readonly Dictionary<string, string> Before, AfterPairs, After;
        private static readonly List<(string Code, int From, int To)> Scripts;

        static DaiocrNames()
        {
            using var table = JsonDocument.Parse(DaiocrJson.ReadResource("name-transliteration.json"));
            Dictionary<string, string> Map(string key) =>
                table.RootElement.GetProperty(key).EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetString() ?? "", StringComparer.Ordinal);
            Before = Map("before"); AfterPairs = Map("after_pairs"); After = Map("after");
            Scripts = table.RootElement.GetProperty("scripts").EnumerateArray()
                .Select(s => (s.GetProperty("code").GetString()!, Convert.ToInt32(s.GetProperty("from").GetString(), 16),
                              Convert.ToInt32(s.GetProperty("to").GetString(), 16))).ToList();
        }

        /// <summary>True when the printed name already has only plain characters (case aside).</summary>
        public static bool IsPlain(string text, bool organization = false) => (organization ? OrganizationPlain : PersonPlain).IsMatch(text);

        /// <summary>The plain form of a name; null for null, or when the table cannot convert it.</summary>
        public static string? ToPlain(string? text, bool organization = false)
        {
            if (text == null) return null;
            var s = new StringBuilder();
            foreach (char c in text.Normalize(NormalizationForm.FormC))
                s.Append(Before.TryGetValue(c.ToString(), out var b) ? b : c.ToString());
            string decomposed = s.ToString().Normalize(NormalizationForm.FormD);
            string upper = new string(decomposed.Where(c => CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark).ToArray())
                .ToUpperInvariant();
            foreach (var pair in AfterPairs) upper = upper.Replace(pair.Key, pair.Value);
            var mapped = new StringBuilder();
            foreach (char c in upper) mapped.Append(After.TryGetValue(c.ToString(), out var a) ? a : c.ToString());
            var output = new StringBuilder();
            foreach (char c in mapped.ToString())
            {
                if ((c >= 'A' && c <= 'Z') || (organization && c >= '0' && c <= '9')) output.Append(c);
                else if (c < 128) output.Append(' ');
                else return null;
            }
            string plain = string.Join(" ", output.ToString().Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries));
            return plain.Length == 0 ? null : plain;
        }

        /// <summary>ISO 15924 code of the name: the most frequent script other than Latin among its letters, else Latn.</summary>
        public static string ScriptOf(params string?[] texts)
        {
            var count = new Dictionary<string, int>(StringComparer.Ordinal);
            foreach (var text in texts)
                foreach (char c in text ?? "")
                {
                    if (!char.IsLetter(c)) continue;
                    var code = Scripts.Where(s => s.From <= c && c <= s.To).Select(s => s.Code).FirstOrDefault();
                    if (code != null && code != "Latn") count[code] = count.TryGetValue(code, out var n) ? n + 1 : 1;
                }
            return count.Count == 0 ? "Latn" : count.OrderByDescending(p => p.Value).ThenBy(p => p.Key, StringComparer.Ordinal).First().Key;
        }

        private static string? Str(JsonNode? node) => node is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;

        private static string? Convert1(string? value, bool organization, string where)
        {
            var plain = ToPlain(value, organization);
            if (value != null && plain == null)
                throw new NameNotConvertibleException($"{where}: the name cannot be converted to plain characters with the DAIOCR table; analyse the original again");
            return plain;
        }

        /// <summary>Put original_name right after the last name key, keeping the order of the other keys.</summary>
        private static void Place(JsonObject obj, JsonNode? value)
        {
            var keys = obj.Select(p => p.Key).ToList();
            int last = keys.FindLastIndex(k => PersonKeys.Contains(k) || k == "name");
            var items = keys.Select(k => (k, obj[k])).ToList();
            foreach (var k in keys) obj.Remove(k);
            for (int i = 0; i < items.Count; i++)
            {
                if (items[i].k != "original_name") obj[items[i].k] = items[i].Item2;
                if (i == last) obj["original_name"] = value;
            }
        }

        public static void PlainPerson(JsonObject obj, string where)
        {
            var printed = PersonKeys.Select(k => Str(obj[k])).ToArray();
            JsonObject? original = null;
            if (!printed.All(v => v == null || IsPlain(v)))
                original = new JsonObject { ["full_name"] = printed[0], ["given_names"] = printed[1], ["surname"] = printed[2], ["script"] = ScriptOf(printed) };
            foreach (var k in PersonKeys)
                if (obj.ContainsKey(k)) obj[k] = Convert1(Str(obj[k]), false, $"{where}.{k}");
            Place(obj, original);
        }

        public static void PlainSingle(JsonObject obj, string where)
        {
            string? name = Str(obj["name"]);
            JsonObject? original = name == null || IsPlain(name, true) ? null : new JsonObject { ["name"] = name, ["script"] = ScriptOf(name) };
            obj["name"] = Convert1(name, true, $"{where}.name");
            Place(obj, original);
        }

        /// <summary>Apply SPEC §8.5 to every name of a 0.4 document, in place (used by the 0.3 → 0.4 migration).</summary>
        public static JsonObject PlainNames(JsonObject doc)
        {
            if (doc["key_entities"] is JsonObject entities)
            {
                if (entities["persons"] is JsonArray persons)
                    for (int i = 0; i < persons.Count; i++)
                        if (persons[i] is JsonObject p)
                        {
                            PlainPerson(p, $"key_entities.persons[{i}]");
                            if (p["affiliations"] is JsonArray affiliations)
                                for (int j = 0; j < affiliations.Count; j++)
                                    if (affiliations[j] is JsonObject a && Str(a["organization"]) is string org)
                                        a["organization"] = Convert1(org, true, $"key_entities.persons[{i}].affiliations[{j}].organization");
                        }
                if (entities["organizations"] is JsonArray organizations)
                    for (int i = 0; i < organizations.Count; i++)
                        if (organizations[i] is JsonObject o) PlainSingle(o, $"key_entities.organizations[{i}]");
            }
            if (doc["data"] is not JsonObject data) return doc;
            if (data["holder"] is JsonObject holder) PlainPerson(holder, "data.holder");
            if (data["company"] is JsonObject company) PlainSingle(company, "data.company");
            foreach (var key in new[] { "officers", "beneficial_owners" })
                if (data[key] is JsonArray list)
                    for (int i = 0; i < list.Count; i++)
                        if (list[i] is JsonObject item && item["person"] is JsonObject person) PlainPerson(person, $"data.{key}[{i}].person");
            if (data["shareholders"] is JsonArray holders)
                for (int i = 0; i < holders.Count; i++)
                    if (holders[i] is JsonObject item) PlainSingle(item, $"data.shareholders[{i}]");
            if (data["ownership_structure"] is JsonArray links)
                for (int i = 0; i < links.Count; i++)
                    foreach (var side in new[] { "owner", "owned" })
                        if (links[i] is JsonObject link && link[side] is JsonObject party) PlainSingle(party, $"data.ownership_structure[{i}].{side}");
            return doc;
        }
    }
}
