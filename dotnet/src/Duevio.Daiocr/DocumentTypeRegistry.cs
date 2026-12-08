using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace Duevio.Daiocr
{
    /// <summary>An entry of the document type registry (SPEC §5.4.2).</summary>
    public sealed class DocumentTypeEntry
    {
        public int TypeId { get; set; }
        public string Category { get; set; } = "";
        public string? Subtype { get; set; }
        public string Name { get; set; } = "";
        public string Description { get; set; } = "";
        public Dictionary<string, string> LocalNames { get; set; } = new Dictionary<string, string>();
        public string Since { get; set; } = "0.1";
        public string Status { get; set; } = "active";
        public int? ReplacedBy { get; set; }
        public bool IsDeprecated => Status == "deprecated";
        public override string ToString() => $"{TypeId} {Category}/{Subtype} {Name}";
    }

    public sealed class RegistryCategory
    {
        public string Category { get; set; } = "";
        public List<int> IdRange { get; set; } = new List<int>();
        public string? DataProfile { get; set; }
        public string Since { get; set; } = "";
        public string Description { get; set; } = "";
    }

    /// <summary>Permanent numeric IDs of document types. <see cref="Default"/> is the copy bundled with the library.</summary>
    public sealed class DocumentTypeRegistry
    {
        public const int OtherUnregistered = 9000;

        public int RegistryVersion { get; set; }
        public string SpecVersion { get; set; } = "";
        public List<RegistryCategory> Categories { get; set; } = new List<RegistryCategory>();
        public List<DocumentTypeEntry> Types { get; set; } = new List<DocumentTypeEntry>();

        private static DocumentTypeRegistry? _default;
        public static DocumentTypeRegistry Default => _default ??= Parse(DaiocrJson.ReadResource("document-types.json"));

        public static DocumentTypeRegistry Parse(string json) =>
            JsonSerializer.Deserialize<DocumentTypeRegistry>(json, DaiocrJson.Options) ?? new DocumentTypeRegistry();

        public static DocumentTypeRegistry FromFile(string path) => Parse(File.ReadAllText(path));

        public DocumentTypeEntry? Get(int typeId) => Types.FirstOrDefault(t => t.TypeId == typeId);

        public bool IsKnown(int typeId) => Get(typeId) != null;

        /// <summary>Entry for a category/subtype pair; an unregistered <c>other</c> subtype maps to 9000.</summary>
        public DocumentTypeEntry? Lookup(string category, string? subtype) =>
            Types.FirstOrDefault(t => t.Category == category && t.Subtype == subtype)
            ?? (category == "other" ? Get(OtherUnregistered) : null);

        public int? TypeIdFor(string category, string? subtype) => Lookup(category, subtype)?.TypeId;

        /// <summary>True if the subtype is listed under its own ID (so 9000 must not be used for it).</summary>
        public bool IsRegisteredSubtype(string category, string? subtype) =>
            Types.Any(t => t.Category == category && t.Subtype == subtype);
    }
}
