using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Duevio.Daiocr
{
    /// <summary>A .daiocr file (SPEC §4). Load it with <see cref="DaiocrFiles.Load"/>.</summary>
    /// <remarks>Property names map to the snake_case JSON keys. Unknown keys are preserved in <see cref="Extra"/>.</remarks>
    public sealed class DaiocrDocument
    {
        public string DaiocrVersion { get; set; } = DaiocrMigration.CurrentVersion;
        public Source Source { get; set; } = new Source();
        public Processing Processing { get; set; } = new Processing();
        public string GeneratedLanguage { get; set; } = "en";
        public string Summary { get; set; } = "";
        public DocumentType DocumentType { get; set; } = new DocumentType();
        public List<DocumentPart> Documents { get; set; } = new List<DocumentPart>();
        public KeyEntities KeyEntities { get; set; } = new KeyEntities();
        /// <summary>Type-specific data; use <see cref="Identity"/> or <see cref="Company"/> for typed access.</summary>
        public JsonElement? Data { get; set; }
        public List<Page> Pages { get; set; } = new List<Page>();
        public Dictionary<string, string> UnreadableFields { get; set; } = new Dictionary<string, string>();
        public List<DaiocrWarning> Warnings { get; set; } = new List<DaiocrWarning>();

        /// <summary>Keys not defined by this version of the library (kept when the file is saved again).</summary>
        [JsonExtensionData]
        public Dictionary<string, JsonElement>? Extra { get; set; }

        /// <summary>Path of the sidecar this document was loaded from, if any.</summary>
        [JsonIgnore] public string? FilePath { get; set; }

        /// <summary>Version found on disk when the file was converted in memory while loading (e.g. "0.1"); null otherwise.</summary>
        [JsonIgnore] public string? OriginalVersion { get; set; }
        [JsonIgnore] public bool WasMigrated => OriginalVersion != null;

        // ------------------------------------------------------------------ processing steps (SPEC §5.2.1)
        /// <summary>The step with the given name: ocr, classification, summary, key_entities or data.</summary>
        public ProcessingStep Step(string name) => Processing.Steps.Get(name);

        /// <summary>True if the step was completed, i.e. its empty results mean "nothing found".</summary>
        public bool IsCompleted(string step) => Step(step).IsCompleted;

        /// <summary>Steps that are neither completed nor not applicable.</summary>
        [JsonIgnore]
        public IReadOnlyList<string> IncompleteSteps => ProcessingSteps.Names
            .Where(n => Step(n).Status != "completed" && Step(n).Status != "not_applicable").ToList();

        // ------------------------------------------------------------------ shortcuts
        [JsonIgnore] public int TypeId => DocumentType.TypeId;
        [JsonIgnore] public string Category => DocumentType.Category;
        [JsonIgnore] public bool IsIdentityDocument => Category == "identity_document";
        [JsonIgnore] public bool IsCompanyRegistryExtract => Category == "company_registry_extract";
        [JsonIgnore] public bool IsMultipleDocuments => Category == "multiple_documents";
        [JsonIgnore] public IEnumerable<KeyPerson> PrimaryPersons => KeyEntities.Persons.Where(p => p.IsPrimary);
        [JsonIgnore] public IEnumerable<KeyOrganization> PrimaryOrganizations => KeyEntities.Organizations.Where(o => o.IsPrimary);

        /// <summary>Identity document data (SPEC §6), or null for other categories.</summary>
        [JsonIgnore]
        public IdentityData? Identity => IsIdentityDocument && Data.HasValue && Data.Value.ValueKind == JsonValueKind.Object
            ? Data.Value.Deserialize<IdentityData>(DaiocrJson.Options) : null;

        /// <summary>Company registry extract data (SPEC §7), or null for other categories.</summary>
        [JsonIgnore]
        public CompanyData? Company => IsCompanyRegistryExtract && Data.HasValue && Data.Value.ValueKind == JsonValueKind.Object
            ? Data.Value.Deserialize<CompanyData>(DaiocrJson.Options) : null;

        /// <summary>Text of page <paramref name="number"/> (1-based).</summary>
        public string PageText(int number) =>
            (Pages.FirstOrDefault(p => p.Number == number) ?? throw new ArgumentOutOfRangeException(nameof(number))).Text;

        /// <summary>All page texts separated by a form feed.</summary>
        [JsonIgnore] public string FullText => string.Join("\f", Pages.Select(p => p.Text));

        /// <summary>Value at a field path such as <c>data.holder.address.city</c> or <c>pages[0].text</c>; null if absent.</summary>
        public JsonElement? Get(string path) => DaiocrJson.Navigate(DaiocrJson.ToElement(this), path);

        /// <summary>Why a field has or has not a value: present, absent, illegible, probably_illegible or missing_field (SPEC §9.1).</summary>
        public string Status(string path)
        {
            var value = Get(path);
            if (value == null) return "missing_field";
            var v = value.Value;
            bool empty = v.ValueKind == JsonValueKind.Null
                         || (v.ValueKind == JsonValueKind.Array && v.GetArrayLength() == 0)
                         || (v.ValueKind == JsonValueKind.String && v.GetString() == "");
            if (!empty) return "present";
            return UnreadableFields.TryGetValue(path, out var why) ? why : "absent";
        }

        /// <summary>Every identifier of every key entity.</summary>
        public IEnumerable<Identifier> AllIdentifiers() =>
            KeyEntities.Persons.SelectMany(p => p.Identifiers).Concat(KeyEntities.Organizations.SelectMany(o => o.Identifiers));

        public override string ToString() => $"{Source.FileName} [{TypeId} {Category}]";
    }

    public sealed class Source
    {
        public string FileName { get; set; } = "";
        public string MimeType { get; set; } = "application/octet-stream";
        public long SizeBytes { get; set; }
        public string Sha256 { get; set; } = "";
        public int PageCount { get; set; } = 1;
    }

    public sealed class Processing
    {
        public string GeneratedAt { get; set; } = "";
        public int Revision { get; set; } = 1;
        public Software? Producer { get; set; }
        public ProcessingSteps Steps { get; set; } = new ProcessingSteps();
        public List<string> DetectedLanguages { get; set; } = new List<string>();
    }

    /// <summary>The five processing steps (SPEC §5.2.1), always all present.</summary>
    public sealed class ProcessingSteps
    {
        public static readonly IReadOnlyList<string> Names = new[] { "ocr", "classification", "summary", "key_entities", "data" };

        public ProcessingStep Ocr { get; set; } = new ProcessingStep();
        public ProcessingStep Classification { get; set; } = new ProcessingStep();
        public ProcessingStep Summary { get; set; } = new ProcessingStep();
        public ProcessingStep KeyEntities { get; set; } = new ProcessingStep();
        public ProcessingStep Data { get; set; } = new ProcessingStep();

        public ProcessingStep Get(string name)
        {
            switch (name)
            {
                case "ocr": return Ocr;
                case "classification": return Classification;
                case "summary": return Summary;
                case "key_entities": return KeyEntities;
                case "data": return Data;
                default: throw new ArgumentException("unknown step " + name, nameof(name));
            }
        }
    }

    public sealed class ProcessingStep
    {
        /// <summary>completed, not_performed, failed, not_applicable or unknown (files converted from 0.1).</summary>
        public string Status { get; set; } = "not_performed";
        public Software? Engine { get; set; }
        public string? CompletedAt { get; set; }
        /// <summary>The engine tried first, if this result comes from a fallback.</summary>
        public Software? FallbackFrom { get; set; }
        public string? Message { get; set; }

        [JsonIgnore] public bool IsCompleted => Status == "completed";
    }

    public sealed class Software
    {
        public string Name { get; set; } = "";
        public string? Version { get; set; }
    }

    public sealed class DocumentType
    {
        /// <summary>Permanent ID from the document type registry (SPEC §5.4.2).</summary>
        public int TypeId { get; set; }
        public string Category { get; set; } = "unknown";
        public string? Subtype { get; set; }
        public string? Label { get; set; }
        public string? Country { get; set; }
        public double Confidence { get; set; }

        /// <summary>English name from the bundled registry, or null if the ID is unknown.</summary>
        [JsonIgnore] public string? Name => DocumentTypeRegistry.Default.Get(TypeId)?.Name;
    }

    public sealed class DocumentPart
    {
        public List<int> Pages { get; set; } = new List<int>();
        public string Description { get; set; } = "";
        public DocumentType DocumentType { get; set; } = new DocumentType();
    }

    public sealed class KeyEntities
    {
        public List<KeyPerson> Persons { get; set; } = new List<KeyPerson>();
        public List<KeyOrganization> Organizations { get; set; } = new List<KeyOrganization>();
    }

    public sealed class KeyPerson
    {
        public string FullName { get; set; } = "";
        public string? GivenNames { get; set; }
        public string? Surname { get; set; }
        public OriginalPersonName? OriginalName { get; set; }
        public string? BirthDate { get; set; }
        public List<string> Roles { get; set; } = new List<string>();
        public List<Affiliation> Affiliations { get; set; } = new List<Affiliation>();
        public List<Identifier> Identifiers { get; set; } = new List<Identifier>();
        public string? Context { get; set; }
        public bool IsPrimary { get; set; }
        public List<int> Pages { get; set; } = new List<int>();

        /// <summary>Value of the first identifier with the given scheme (e.g. "TIN").</summary>
        public string? Identifier(string scheme) => Identifiers.FirstOrDefault(i => i.Scheme == scheme)?.Value;
    }

    /// <summary>A person's name as printed, when it is not plain (SPEC 8.5, 0.4).</summary>
    public sealed class OriginalPersonName
    {
        public string? FullName { get; set; }
        public string? GivenNames { get; set; }
        public string? Surname { get; set; }
        /// <summary>ISO 15924 code of the script (Latn, Grek, Cyrl, Hani...).</summary>
        public string Script { get; set; } = "Latn";
    }

    /// <summary>An organization's (or a shareholder's) name as printed, when it is not plain (SPEC 8.5, 0.4).</summary>
    public sealed class OriginalName
    {
        public string Name { get; set; } = "";
        /// <summary>ISO 15924 code of the script (Latn, Grek, Cyrl, Hani...).</summary>
        public string Script { get; set; } = "Latn";
    }

    public sealed class Affiliation
    {
        public string Organization { get; set; } = "";
        public string? Role { get; set; }
    }

    public sealed class KeyOrganization
    {
        public string Name { get; set; } = "";
        public OriginalName? OriginalName { get; set; }
        public List<string> Roles { get; set; } = new List<string>();
        public List<Identifier> Identifiers { get; set; } = new List<Identifier>();
        public string? Context { get; set; }
        public bool IsPrimary { get; set; }
        public List<int> Pages { get; set; } = new List<int>();

        public string? Identifier(string scheme) => Identifiers.FirstOrDefault(i => i.Scheme == scheme)?.Value;
    }

    public sealed class Identifier
    {
        /// <summary>TIN, VAT, COMPANY_REGISTRY_NUMBER, EUID, LEI, NATIONAL_ID, SOCIAL_SECURITY or OTHER.</summary>
        public string Scheme { get; set; } = "OTHER";
        public string? Country { get; set; }
        public string Value { get; set; } = "";
        public string? LocalName { get; set; }
    }

    public sealed class Page
    {
        public int Number { get; set; }
        public string Text { get; set; } = "";
        public double? Confidence { get; set; }
        public string? Language { get; set; }
    }

    /// <summary>An entry of <c>warnings</c>; plain-string warnings are read with only <see cref="Message"/> set.</summary>
    [JsonConverter(typeof(DaiocrWarningConverter))]
    public sealed class DaiocrWarning
    {
        public string? Code { get; set; }
        public string Message { get; set; } = "";
        public string? Field { get; set; }
        /// <summary>Machine-readable reason of the code (0.4), e.g. "missing_side" for INCOMPLETE_DOCUMENT.</summary>
        public string? Reason { get; set; }
    }

    public sealed class Address
    {
        public string? Full { get; set; }
        public string? Street { get; set; }
        public string? HouseNumber { get; set; }
        public string? PostalCode { get; set; }
        public string? City { get; set; }
        public string? Region { get; set; }
        public string? Country { get; set; }
    }

    // ---------------------------------------------------------------------- identity_document (SPEC §6)
    public sealed class IdentityData
    {
        public IdentityDocumentInfo Document { get; set; } = new IdentityDocumentInfo();
        public Holder Holder { get; set; } = new Holder();
        public Dictionary<string, JsonElement> AdditionalFields { get; set; } = new Dictionary<string, JsonElement>();
    }

    public sealed class IdentityDocumentInfo
    {
        public string? Type { get; set; }
        public string? Number { get; set; }
        public string? IssuingCountry { get; set; }
        public string? IssuingAuthority { get; set; }
        public string? PlaceOfIssue { get; set; }
        public string? IssueDate { get; set; }
        public string? ExpiryDate { get; set; }
        public bool? IsExpired { get; set; }
        public string? Mrz { get; set; }
        public List<DrivingCategory> DrivingCategories { get; set; } = new List<DrivingCategory>();
    }

    public sealed class DrivingCategory
    {
        public string Category { get; set; } = "";
        public string? IssueDate { get; set; }
        public string? ExpiryDate { get; set; }
    }

    public sealed class Holder
    {
        public string? Surname { get; set; }
        public string? GivenNames { get; set; }
        public string? FullName { get; set; }
        public OriginalPersonName? OriginalName { get; set; }
        public string? Sex { get; set; }
        public string? BirthDate { get; set; }
        public string? BirthPlace { get; set; }
        public string? BirthCountry { get; set; }
        public List<string> Nationalities { get; set; } = new List<string>();
        public Address? Address { get; set; }
        public List<Identifier> Identifiers { get; set; } = new List<Identifier>();
        public int? HeightCm { get; set; }
        public string? EyeColor { get; set; }
        public string? MaritalStatus { get; set; }
        /// <summary>stateless, refugee, subsidiary_protection or null (0.4).</summary>
        public string? ProtectionStatus { get; set; }
    }

    // ---------------------------------------------------------------------- company_registry_extract (SPEC §7)
    public sealed class CompanyData
    {
        public CompanyInfo Company { get; set; } = new CompanyInfo();
        public RegistryInfo Registry { get; set; } = new RegistryInfo();
        public List<Officer> Officers { get; set; } = new List<Officer>();
        public List<Shareholder> Shareholders { get; set; } = new List<Shareholder>();
        public List<BeneficialOwner> BeneficialOwners { get; set; } = new List<BeneficialOwner>();
        public List<OwnershipLink> OwnershipStructure { get; set; } = new List<OwnershipLink>();
        public Dictionary<string, JsonElement> AdditionalFields { get; set; } = new Dictionary<string, JsonElement>();
    }

    public sealed class CompanyInfo
    {
        public string? Name { get; set; }
        public OriginalName? OriginalName { get; set; }
        public string? LegalForm { get; set; }
        public string? LegalFormCode { get; set; }
        public string? Status { get; set; }
        public string? IncorporationDate { get; set; }
        public Address? RegisteredOffice { get; set; }
        public Address? Headquarters { get; set; }
        public List<Office> OtherOffices { get; set; } = new List<Office>();
        public string? ActivityDescription { get; set; }
        public List<ActivityCode> ActivityCodes { get; set; } = new List<ActivityCode>();
        public List<Identifier> Identifiers { get; set; } = new List<Identifier>();
        public ShareCapital? ShareCapital { get; set; }
        public Contacts? Contacts { get; set; }
        public string? CountryOfIncorporation { get; set; }
        /// <summary>company, partnership, foundation, trust, association, other or null (0.4).</summary>
        public string? EntityKind { get; set; }

        public string? Identifier(string scheme) => Identifiers.FirstOrDefault(i => i.Scheme == scheme)?.Value;
    }

    public sealed class Office
    {
        public string Type { get; set; } = "";
        public Address? Address { get; set; }
    }

    public sealed class ActivityCode
    {
        public string System { get; set; } = "";
        public string Code { get; set; } = "";
        public string? Description { get; set; }
    }

    public sealed class ShareCapital
    {
        public double? Amount { get; set; }
        public double? PaidIn { get; set; }
        public string? Currency { get; set; }
    }

    public sealed class Contacts
    {
        public string? Email { get; set; }
        public string? CertifiedEmail { get; set; }
        public string? Phone { get; set; }
        public string? Website { get; set; }
    }

    public sealed class RegistryInfo
    {
        public string? Name { get; set; }
        public string? Country { get; set; }
        public string? ExtractDate { get; set; }
        public string? DocumentNumber { get; set; }
    }

    public sealed class Officer
    {
        public OfficerPerson Person { get; set; } = new OfficerPerson();
        public List<string> Roles { get; set; } = new List<string>();
        public string? AppointmentDate { get; set; }
        public string? TermEnd { get; set; }
        public bool? Nominee { get; set; }
    }

    /// <summary>A natural person named in a company document (party_person, 0.4).</summary>
    public sealed class OfficerPerson
    {
        public string FullName { get; set; } = "";
        public string? GivenNames { get; set; }
        public string? Surname { get; set; }
        public OriginalPersonName? OriginalName { get; set; }
        public string? BirthDate { get; set; }
        public string? BirthPlace { get; set; }
        public string? BirthCountry { get; set; }
        public List<string> Nationalities { get; set; } = new List<string>();
        public Address? Residence { get; set; }
        public List<Identifier> Identifiers { get; set; } = new List<Identifier>();
    }

    public sealed class BeneficialOwner
    {
        public OfficerPerson Person { get; set; } = new OfficerPerson();
        public BeneficialInterest Interest { get; set; } = new BeneficialInterest();
        public string? Since { get; set; }
    }

    public sealed class BeneficialInterest
    {
        /// <summary>ownership, control, ownership_and_control, senior_managing_official, other or null.</summary>
        public string? Kind { get; set; }
        public double? Percentage { get; set; }
        public string? Description { get; set; }
    }

    public sealed class OwnershipParty
    {
        public string Type { get; set; } = "organization";
        public string Name { get; set; } = "";
        public OriginalName? OriginalName { get; set; }
        public List<Identifier> Identifiers { get; set; } = new List<Identifier>();
    }

    public sealed class OwnershipLink
    {
        public OwnershipParty Owner { get; set; } = new OwnershipParty();
        public OwnershipParty Owned { get; set; } = new OwnershipParty();
        public double? SharePercentage { get; set; }
        public string? Relationship { get; set; }
    }

    public sealed class Shareholder
    {
        /// <summary>person or organization.</summary>
        public string Type { get; set; } = "person";
        public string Name { get; set; } = "";
        public OriginalName? OriginalName { get; set; }
        public List<Identifier> Identifiers { get; set; } = new List<Identifier>();
        public double? SharePercentage { get; set; }
        public double? ShareValue { get; set; }
        public bool? Nominee { get; set; }
    }
}
