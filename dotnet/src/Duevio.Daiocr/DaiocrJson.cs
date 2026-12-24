using System;
using System.IO;
using System.Reflection;
using System.Text.Encodings.Web;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace Duevio.Daiocr
{
    /// <summary>JSON settings and helpers shared by the library.</summary>
    public static class DaiocrJson
    {
        /// <summary>snake_case keys, nulls written (SPEC P2), 2-space indentation, readable accents, LF line ends.</summary>
        public static readonly JsonSerializerOptions Options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            DictionaryKeyPolicy = null,
            WriteIndented = true,
            NewLine = "\n",
            Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            DefaultIgnoreCondition = JsonIgnoreCondition.Never,
            ReadCommentHandling = JsonCommentHandling.Disallow,
        };

        /// <summary>The official JSON Schema (draft 2020-12) of the current version, for any JSON Schema validator.</summary>
        public static string SchemaJson => SchemaFor(DaiocrMigration.CurrentVersion);

        /// <summary>The JSON Schema of a published version ("0.1", "0.2"…).</summary>
        public static string SchemaFor(string version) => ReadResource($"daiocr-{version}.schema.json");

        /// <summary>Parse a document. Older versions are converted in memory to the current one
        /// (see <see cref="DaiocrDocument.OriginalVersion"/>); pass <paramref name="migrate"/> = false to refuse them.</summary>
        public static DaiocrDocument Parse(string json, bool migrate = true)
        {
            var node = JsonNode.Parse(json) as JsonObject ?? throw new InvalidDataException("a .daiocr document must be a JSON object");
            string? version = (string?)node["daiocr_version"];
            string? original = null;
            if (migrate && version != DaiocrMigration.CurrentVersion && DaiocrMigration.SupportedVersions.Contains(version ?? ""))
            {
                original = version;
                node = DaiocrMigration.Migrate(node);
            }
            var doc = node.Deserialize<DaiocrDocument>(Options) ?? throw new InvalidDataException("empty .daiocr document");
            doc.OriginalVersion = original;
            return doc;
        }

        public static string Serialize(DaiocrDocument document) =>
            JsonSerializer.Serialize(document, Options) + "\n";

        internal static JsonElement ToElement(DaiocrDocument document) =>
            JsonSerializer.SerializeToElement(document, Options);

        private static readonly Regex PathToken = new Regex(@"([a-z_]+)|\[(\d+)\]", RegexOptions.Compiled);

        /// <summary>Follow a field path (<c>data.holder.surname</c>, <c>pages[0].text</c>); null if it does not exist.</summary>
        public static JsonElement? Navigate(JsonElement root, string path)
        {
            JsonElement node = root;
            foreach (Match m in PathToken.Matches(path))
            {
                if (m.Groups[1].Success)
                {
                    if (node.ValueKind != JsonValueKind.Object || !node.TryGetProperty(m.Groups[1].Value, out node))
                        return null;
                }
                else
                {
                    int i = int.Parse(m.Groups[2].Value);
                    if (node.ValueKind != JsonValueKind.Array || i >= node.GetArrayLength()) return null;
                    node = node[i];
                }
            }
            return node;
        }

        internal static string ReadResource(string name)
        {
            var asm = typeof(DaiocrJson).GetTypeInfo().Assembly;
            using var stream = asm.GetManifestResourceStream("Duevio.Daiocr.Resources." + name)
                               ?? throw new InvalidOperationException("missing resource " + name);
            using var reader = new StreamReader(stream);
            return reader.ReadToEnd();
        }
    }

    internal sealed class DaiocrWarningConverter : JsonConverter<DaiocrWarning>
    {
        public override DaiocrWarning Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
        {
            if (reader.TokenType == JsonTokenType.String)
                return new DaiocrWarning { Message = reader.GetString() ?? "" };
            using var doc = JsonDocument.ParseValue(ref reader);
            var e = doc.RootElement;
            string? Str(string key) => e.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
            return new DaiocrWarning { Code = Str("code"), Message = Str("message") ?? "", Field = Str("field"), Reason = Str("reason") };
        }

        public override void Write(Utf8JsonWriter writer, DaiocrWarning value, JsonSerializerOptions options)
        {
            writer.WriteStartObject();
            writer.WriteString("code", value.Code);
            writer.WriteString("message", value.Message);
            writer.WriteString("field", value.Field);
            writer.WriteString("reason", value.Reason);
            writer.WriteEndObject();
        }
    }
}
