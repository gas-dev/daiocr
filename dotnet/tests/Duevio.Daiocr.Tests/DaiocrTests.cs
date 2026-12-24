using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using Duevio.Daiocr;
using Xunit;

public class DaiocrTests
{
    private static readonly string Examples = FindExamples();

    private static string FindExamples()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir != null && !Directory.Exists(Path.Combine(dir.FullName, "examples"))) dir = dir.Parent;
        return Path.Combine(dir?.FullName ?? throw new DirectoryNotFoundException("examples"), "examples");
    }

    private static string Ex(string name) => Path.Combine(Examples, name);

    public static TheoryData<string> AllExamples()
    {
        var data = new TheoryData<string>();
        foreach (var f in Directory.GetFiles(Examples, "*.daiocr")) data.Add(Path.GetFileName(f));
        return data;
    }

    [Theory, MemberData(nameof(AllExamples))]
    public void Examples_are_valid(string name)
    {
        var errors = DaiocrValidator.ValidateFile(Ex(name)).Where(i => i.IsError).ToList();
        Assert.True(errors.Count == 0, string.Join("\n", errors));
    }

    [Theory, MemberData(nameof(AllExamples))]
    public void Round_trip_keeps_every_value(string name)
    {
        string original = File.ReadAllText(Ex(name));
        string again = DaiocrJson.Serialize(DaiocrJson.Parse(original));
        Assert.True(JsonNode.DeepEquals(JsonNode.Parse(original), JsonNode.Parse(again)), name);
    }

    [Fact]
    public void Reads_identity_card()
    {
        var doc = DaiocrFiles.Load(Ex("id_card_example.pdf"));
        Assert.Equal(1002, doc.TypeId);
        Assert.Equal("Identity card", doc.DocumentType.Name);
        Assert.Equal("MARIO ROSSI", doc.PrimaryPersons.Single().FullName);   // 0.4: plain names (SPEC 8.5)
        Assert.Equal("RSSMRA00A00Z000X", doc.PrimaryPersons.Single().Identifier("TIN"));
        Assert.Equal("CA00000AA", doc.Identity!.Document.Number);
        Assert.Equal("Milano", doc.Identity.Holder.Address!.City);
        Assert.Null(doc.Company);
        Assert.StartsWith("REPUBBLICA ITALIANA", doc.PageText(1));
    }

    [Fact]
    public void Reads_company_registry_extract()
    {
        var doc = DaiocrFiles.Load(Ex("registry_extract_example.pdf.daiocr"));
        Assert.Equal(2001, doc.TypeId);
        Assert.False(string.IsNullOrEmpty(doc.Company!.Company.Name));
        Assert.NotEmpty(doc.Company.Officers);
    }

    [Fact]
    public void Field_status()
    {
        var doc = DaiocrFiles.Load(Ex("driving_licence_example.pdf.daiocr"));
        Assert.Equal("probably_illegible", doc.Status("data.holder.sex"));
        Assert.Equal("absent", doc.Status("data.holder.eye_color"));
        Assert.Equal("present", doc.Status("data.holder.surname"));
        Assert.Equal("missing_field", doc.Status("data.nope"));
        Assert.Equal(2, doc.Identity!.Document.DrivingCategories.Count);
    }

    [Fact]
    public void Multiple_documents()
    {
        var doc = DaiocrFiles.Load(Ex("bundle_example.pdf.daiocr"));
        Assert.True(doc.IsMultipleDocuments);
        Assert.Null(doc.Identity);
        Assert.Equal(new[] { 1002, 2001, 9004 }, doc.Documents.Select(d => d.DocumentType.TypeId));
    }

    [Fact]
    public void Validator_finds_page_coverage_and_registry_errors()
    {
        var doc = DaiocrFiles.Load(Ex("bundle_example.pdf.daiocr"));
        doc.Documents[2].Pages = new() { 5 };
        doc.Documents[0].DocumentType.TypeId = 1001;
        var msgs = string.Join("\n", DaiocrValidator.Validate(doc).Where(i => i.IsError));
        Assert.Contains("already belongs", msgs);
        Assert.Contains("not assigned", msgs);
        Assert.Contains("subtype", msgs);
    }

    [Fact]
    public void Unknown_type_id_is_a_warning()
    {
        var doc = DaiocrFiles.Load(Ex("contract_example.pdf.daiocr"));
        doc.DocumentType.TypeId = 9500;
        var issues = DaiocrValidator.Validate(doc);
        Assert.DoesNotContain(issues, i => i.IsError);
        Assert.Contains(issues, i => i.Message.Contains("not in registry"));
    }

    [Fact]
    public void Save_keeps_history_and_revision()
    {
        string dir = Path.Combine(Path.GetTempPath(), "daiocr-test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try
        {
            string original = Path.Combine(dir, "scan.png");
            File.WriteAllText(original, "specimen");
            var doc = DaiocrFiles.Load(Ex("unknown_example.png.daiocr"));
            doc.Source = DaiocrFiles.MakeSource(original, 1);

            DaiocrFiles.Save(doc, original);
            DaiocrFiles.Save(doc, original);
            DaiocrFiles.Save(doc, original);

            Assert.Equal(new[] { "scan.png.daiocr.old1", "scan.png.daiocr.old2" },
                         DaiocrFiles.HistoryFiles(original).Select(Path.GetFileName));
            Assert.Equal(3, DaiocrFiles.Load(original).Processing.Revision);
            Assert.Equal(new[] { Path.Combine(dir, "scan.png.daiocr") }, DaiocrFiles.FindSidecars(dir));
            Assert.DoesNotContain(DaiocrValidator.ValidateFile(original), i => i.IsError);
            Assert.DoesNotContain("\r\n", File.ReadAllText(original + ".daiocr"));

            DaiocrFiles.Save(doc, original, maxHistory: 1);
            Assert.Equal(new[] { "scan.png.daiocr.old3" }, DaiocrFiles.HistoryFiles(original).Select(Path.GetFileName));
        }
        finally { Directory.Delete(dir, true); }
    }

    [Fact]
    public void Csv_export()
    {
        string csv = Path.Combine(Path.GetTempPath(), "daiocr-" + Guid.NewGuid().ToString("N") + ".csv");
        try
        {
            int n = DaiocrRecord.ExportCsv(DaiocrFiles.LoadFolder(Examples), csv);
            Assert.Equal(Directory.GetFiles(Examples, "*.daiocr").Length, n);
            Assert.StartsWith("sidecar,file_name", File.ReadAllText(csv).TrimStart('﻿'));
        }
        finally { File.Delete(csv); }
    }

    [Fact]
    public void Registry_and_schema_are_bundled()
    {
        Assert.Equal("driving_licence", DocumentTypeRegistry.Default.Get(1003)!.Subtype);
        Assert.Equal(9000, DocumentTypeRegistry.Default.TypeIdFor("other", "brand_new_type"));
        Assert.Contains("\"$defs\"", DaiocrJson.SchemaJson);
    }

    // ------------------------------------------------------------------ 0.2: steps, migration
    private static string Fixture01(string name) => Path.Combine(Path.GetDirectoryName(Examples)!, "tests", "fixtures", "v0.1", name);

    public static TheoryData<string> Legacy01()
    {
        var data = new TheoryData<string>();
        foreach (var f in Directory.GetFiles(Path.GetDirectoryName(Fixture01("x"))!, "*.daiocr")) data.Add(Path.GetFileName(f));
        return data;
    }

    [Theory, MemberData(nameof(Legacy01))]
    public void Legacy_01_files_are_read_and_converted(string name)
    {
        var doc = DaiocrFiles.Load(Fixture01(name));
        Assert.Equal(DaiocrMigration.CurrentVersion, doc.DaiocrVersion);
        Assert.Equal("0.1", doc.OriginalVersion);
        Assert.All(ProcessingSteps.Names, n => Assert.Contains(doc.Step(n).Status, new[] { "unknown", "not_applicable" }));
        Assert.DoesNotContain(DaiocrValidator.Validate(doc), i => i.IsError);

        // same conversion as the Python connector: compare with daiocr.migrate() output semantics
        var raw = (JsonObject)JsonNode.Parse(File.ReadAllText(Fixture01(name)))!;
        var migrated = DaiocrMigration.Migrate(raw);
        Assert.Equal(raw["summary"]!.ToJsonString(), migrated["summary"]!.ToJsonString());
        Assert.True(JsonNode.DeepEquals(migrated, DaiocrMigration.Migrate(migrated)));   // idempotent

        // identical to the reference conversion shared with the Python connector
        string golden = Path.Combine(Path.GetDirectoryName(Examples)!, "tests", "fixtures", "v0.1-to-0.4", name);
        Assert.True(JsonNode.DeepEquals(JsonNode.Parse(File.ReadAllText(golden)), migrated), "differs from " + golden);
    }

    [Fact]
    public void Partial_analysis()
    {
        var doc = DaiocrFiles.Load(Ex("partial_analysis_example.pdf.daiocr"));
        Assert.True(doc.IsCompleted("summary"));
        Assert.False(doc.IsCompleted("key_entities"));
        Assert.Empty(doc.KeyEntities.Persons);                       // not searched, not "none found"
        Assert.Equal("failed", doc.Step("data").Status);
        Assert.Equal(new[] { "key_entities", "data" }, doc.IncompleteSteps);
        Assert.Null(doc.Identity);
    }

    [Fact]
    public void Fallback_is_recorded()
    {
        var step = DaiocrFiles.Load(Ex("driving_licence_example.pdf.daiocr")).Step("data");
        Assert.Equal("example-llm-b", step.Engine!.Name);
        Assert.Equal("example-llm", step.FallbackFrom!.Name);
    }

    [Fact]
    public void Step_rules_are_enforced()
    {
        var doc = DaiocrFiles.Load(Ex("partial_analysis_example.pdf.daiocr"));
        doc.KeyEntities.Persons.Add(new KeyPerson { FullName = "X" });
        Assert.Contains(DaiocrValidator.Validate(doc), i => i.IsError && i.Path == "key_entities");

        doc = DaiocrFiles.Load(Ex("contract_example.pdf.daiocr"));
        doc.Processing.Steps.Data.Status = "completed";               // contract has no data profile
        Assert.Contains(DaiocrValidator.Validate(doc), i => i.IsError && i.Path == "processing.steps.data.status");
    }

    [Fact]
    public void Migrate_file_keeps_history()
    {
        string dir = Path.Combine(Path.GetTempPath(), "daiocr-mig-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try
        {
            string target = Path.Combine(dir, "id_card_example.pdf.daiocr");
            File.Copy(Fixture01("id_card_example.pdf.daiocr"), target);
            Assert.NotNull(DaiocrMigration.MigrateFile(target));
            var doc = DaiocrFiles.Load(target);
            Assert.Null(doc.OriginalVersion);
            Assert.Equal(2, doc.Processing.Revision);
            Assert.Equal(new[] { "id_card_example.pdf.daiocr.old1" }, DaiocrFiles.HistoryFiles(target).Select(Path.GetFileName));
            Assert.Null(DaiocrMigration.MigrateFile(target));
        }
        finally { Directory.Delete(dir, true); }
    }
    // ------------------------------------------------------------------ 0.4: AMLR data
    public static TheoryData<string> Legacy03()
    {
        var data = new TheoryData<string>();
        var dir = Path.Combine(Path.GetDirectoryName(Examples)!, "tests", "fixtures", "v0.3");
        foreach (var f in Directory.GetFiles(dir, "*.daiocr")) data.Add(Path.GetFileName(f));
        return data;
    }

    [Theory, MemberData(nameof(Legacy03))]
    public void Legacy_03_files_match_the_python_conversion(string name)
    {
        var root = Path.GetDirectoryName(Examples)!;
        var raw = (JsonObject)JsonNode.Parse(File.ReadAllText(Path.Combine(root, "tests", "fixtures", "v0.3", name)))!;
        var migrated = DaiocrMigration.Migrate(raw);
        Assert.Equal("0.4", (string?)migrated["daiocr_version"]);
        string golden = Path.Combine(root, "tests", "fixtures", "v0.3-to-0.4", name);
        Assert.True(JsonNode.DeepEquals(JsonNode.Parse(File.ReadAllText(golden)), migrated), "differs from " + golden);
        Assert.True(JsonNode.DeepEquals(migrated, DaiocrMigration.Migrate(migrated)));
    }

    [Fact]
    public void Beneficial_owner_role_is_copied_with_the_person_only()
    {
        var root = Path.GetDirectoryName(Examples)!;
        var raw = (JsonObject)JsonNode.Parse(File.ReadAllText(Path.Combine(root, "tests", "fixtures", "v0.3", "registry_extract_example.pdf.daiocr")))!;
        ((JsonArray)raw["data"]!["officers"]![0]!["roles"]!).Add("beneficial_owner");
        var migrated = DaiocrMigration.Migrate(raw);
        var owners = (JsonArray)migrated["data"]!["beneficial_owners"]!;
        Assert.Single(owners);
        Assert.True(JsonNode.DeepEquals(owners[0]!["person"], migrated["data"]!["officers"]![0]!["person"]));
        Assert.Null(owners[0]!["since"]);
        var doc = DaiocrJson.Parse(migrated.ToJsonString());
        Assert.Single(doc.Company!.BeneficialOwners);
        Assert.Null(doc.Company.BeneficialOwners[0].Interest.Kind);
        Assert.DoesNotContain(DaiocrValidator.Validate(doc), i => i.IsError);
    }

    // ------------------------------------------------------------------ 0.3: MRZ check
    [Fact]
    public void Mrz_check_digits_and_visual_zone()
    {
        Assert.Equal("8", DaiocrMrz.CheckDigit("XX1234567"));
        var doc = DaiocrFiles.Load(Ex("passport_example.jpg.daiocr"));
        var raw = (JsonObject)JsonNode.Parse(File.ReadAllText(Ex("passport_example.jpg.daiocr")))!;
        var document = (JsonObject)raw["data"]!["document"]!;
        var holder = (JsonObject)raw["data"]!["holder"]!;
        var check = DaiocrMrz.Check((string?)document["mrz"], document, holder)!;
        Assert.Equal("valid", (string?)check["check_digits"]);
        Assert.Equal("match", (string?)check["visual_zone"]);
        Assert.True(JsonNode.DeepEquals(document["mrz_check"], check));
        holder["birth_date"] = "1964-08-13";
        Assert.Equal("mismatch", (string?)DaiocrMrz.Check((string?)document["mrz"], document, holder)!["visual_zone"]);
        Assert.Null(DaiocrMrz.Check(null, document, holder));
    }

    // 0.4: plain names (SPEC 8.5), same table and results as the Python library
    [Theory]
    [InlineData("Müller", "MUELLER")]
    [InlineData("Łukasz", "LUKASZ")]
    [InlineData("Øster", "OESTER")]
    [InlineData("Weiß", "WEISS")]
    [InlineData("D'Amico", "D AMICO")]
    [InlineData("Anne-Marie", "ANNE MARIE")]
    [InlineData("Nicolò", "NICOLO")]
    [InlineData("Παπαδόπουλος", "PAPADOPOULOS")]
    [InlineData("Иванов", "IVANOV")]
    [InlineData("Ñúñez", "NUNEZ")]
    [InlineData("  Mario   Rossi ", "MARIO ROSSI")]
    public void Plain_names_table(string printed, string plain) => Assert.Equal(plain, DaiocrNames.ToPlain(printed));

    [Fact]
    public void Plain_names_scripts_and_limits()
    {
        Assert.Equal("ACME S R L 2000", DaiocrNames.ToPlain("ACME S.r.l. 2000", organization: true));
        Assert.Equal("STUDIO", DaiocrNames.ToPlain("Studio 54"));
        Assert.Null(DaiocrNames.ToPlain("王小明"));
        Assert.Equal(new[] { "Grek", "Cyrl", "Hani", "Latn" },
            new[] { DaiocrNames.ScriptOf("Παπαδόπουλος"), DaiocrNames.ScriptOf("Иванов"), DaiocrNames.ScriptOf("王小明"), DaiocrNames.ScriptOf("Müller") });
    }

    [Fact]
    public void Name_without_table_stops_the_migration()
    {
        var root = Path.GetDirectoryName(Examples)!;
        var raw = (JsonObject)JsonNode.Parse(File.ReadAllText(Path.Combine(root, "tests", "fixtures", "v0.3", "passport_example.jpg.daiocr")))!;
        ((JsonObject)raw["key_entities"]!["persons"]![0]!)["full_name"] = "王小明";
        Assert.Throws<NameNotConvertibleException>(() => DaiocrMigration.Migrate(raw));
    }
}
