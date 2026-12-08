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
        Assert.Equal("Mario Rossi", doc.PrimaryPersons.Single().FullName);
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
}
