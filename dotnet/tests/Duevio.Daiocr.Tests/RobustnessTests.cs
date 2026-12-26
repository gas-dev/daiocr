using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using Duevio.Daiocr;
using Xunit;

/// <summary>Source verification, safe writes, malformed files and strict validation.</summary>
public sealed class RobustnessTests : IDisposable
{
    private readonly string _dir = Path.Combine(Path.GetTempPath(), "daiocr-rob-" + Guid.NewGuid().ToString("N"));
    private readonly string _original;
    private string Sidecar => _original + ".daiocr";

    public RobustnessTests()
    {
        Directory.CreateDirectory(_dir);
        _original = Path.Combine(_dir, "scan.png");
        File.WriteAllText(_original, "specimen");
        var doc = DaiocrFiles.Load(Path.Combine(Root(), "examples", "unknown_example.png.daiocr"));
        doc.Source = DaiocrFiles.MakeSource(_original, 1);
        DaiocrFiles.Save(doc, _original);
    }

    public void Dispose() => Directory.Delete(_dir, true);

    private static string Root()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir != null && !Directory.Exists(Path.Combine(dir.FullName, "examples"))) dir = dir.Parent;
        return dir?.FullName ?? throw new DirectoryNotFoundException("examples");
    }

    private void Edit(Action<JsonObject> change)
    {
        var node = (JsonObject)JsonNode.Parse(File.ReadAllText(Sidecar))!;
        change(node);
        File.WriteAllText(Sidecar, node.ToJsonString());
    }

    [Fact]
    public void Verify_source()
    {
        Assert.Equal(SourceVerification.Match, DaiocrFiles.VerifySource(_original));
        Assert.Equal(SourceVerification.Match, DaiocrFiles.VerifySource(Sidecar));
        File.WriteAllText(_original, "SPECIMEN");
        Assert.Equal(SourceVerification.Mismatch, DaiocrFiles.VerifySource(_original));
        Assert.Contains(DaiocrValidator.ValidateFileStrict(Sidecar, (f, s) => Array.Empty<string>(), checkSource: true), i => i.Path == "source.sha256");
        File.Delete(_original);
        Assert.Equal(SourceVerification.Missing, DaiocrFiles.VerifySource(Sidecar));
        File.WriteAllText(_original, "specimen");
        Edit(d => d["source"]!["sha256"] = "abc");
        Assert.Equal(SourceVerification.Unverified, DaiocrFiles.VerifySource(Sidecar));
        Edit(d => d["source"] = null);
        Assert.Equal(SourceVerification.Unverified, DaiocrFiles.VerifySource(Sidecar));
    }

    [Theory, InlineData(true), InlineData(false)]
    public void Failed_save_leaves_the_current_file(bool keepHistory)
    {
        if (!OperatingSystem.IsWindows()) return;                  // only Windows refuses to replace an open file
        string before = File.ReadAllText(Sidecar);
        using (new FileStream(Sidecar, FileMode.Open, FileAccess.Read, FileShare.Read))
            Assert.ThrowsAny<Exception>(() => DaiocrFiles.Save(before, _original, keepHistory, maxHistory: 0));
        Assert.Equal(before, File.ReadAllText(Sidecar));
        Assert.Equal(2, Directory.GetFiles(_dir).Length);          // no temporary or history file left
    }

    [Fact]
    public void Save_without_history_replaces_the_file()
    {
        DaiocrFiles.Save(File.ReadAllText(Sidecar), _original, keepHistory: false);
        Assert.Equal(2, DaiocrFiles.Load(_original).Processing.Revision);
        Assert.Equal(2, Directory.GetFiles(_dir).Length);
    }

    [Theory]
    [InlineData("[1]")]
    [InlineData("null")]
    [InlineData("{")]
    [InlineData("{\"daiocr_version\": [1]}")]
    [InlineData("{\"daiocr_version\": \"0.1\", \"document_type\": \"x\", \"processing\": \"x\"}")]
    public void Malformed_files_are_errors_not_exceptions(string json)
    {
        File.WriteAllText(Sidecar, json);
        Assert.Contains(DaiocrValidator.ValidateFile(Sidecar), i => i.IsError);
        Assert.Contains(DaiocrValidator.ValidateFileStrict(Sidecar, (f, s) => Array.Empty<string>()), i => i.IsError);
    }

    [Theory]
    [InlineData("source")]
    [InlineData("processing")]
    [InlineData("document_type")]
    [InlineData("documents")]
    [InlineData("key_entities")]
    [InlineData("pages")]
    [InlineData("unreadable_fields")]
    public void Wrong_blocks_are_errors_not_exceptions(string block)
    {
        foreach (string value in new[] { "null", "\"x\"", "[null]", "{\"a\": 1}" })
        {
            Edit(d => d[block] = JsonNode.Parse(value));
            // an object with only unknown keys reads as an empty block: only the JSON Schema can refuse it everywhere
            var issues = DaiocrValidator.ValidateFile(Sidecar);
            if (value != "{\"a\": 1}") Assert.Contains(issues, i => i.IsError);
        }
    }

    [Fact]
    public void Strict_fails_when_a_check_is_skipped()
    {
        Func<string, string, System.Collections.Generic.IEnumerable<string>> ok = (file, schema) =>
        {
            Assert.Contains("daiocr_version", file);
            Assert.Contains("$schema", schema);
            return Array.Empty<string>();
        };
        Assert.DoesNotContain(DaiocrValidator.ValidateFileStrict(Sidecar, ok, checkSource: true), i => i.IsError);
        Assert.Contains(DaiocrValidator.ValidateFileStrict(Sidecar, null), i => i.IsError);
        Assert.Contains(DaiocrValidator.ValidateFileStrict(Sidecar, (f, s) => new[] { "bad" }), i => i.IsError && i.Message == "bad");

        Edit(d => d["daiocr_version"] = "9.9");
        Assert.DoesNotContain(DaiocrValidator.ValidateFile(Sidecar), i => i.IsError);
        Assert.Single(DaiocrValidator.ValidateFileStrict(Sidecar, ok), i => i.IsError);

        // valid 0.3 file whose names have no conversion to 0.4
        var legacy = (JsonObject)JsonNode.Parse(File.ReadAllText(Path.Combine(Root(), "tests", "fixtures", "v0.3", "passport_example.jpg.daiocr")))!;
        legacy["key_entities"]!["persons"]![0]!["full_name"] = "\u738b\u5c0f\u660e";
        File.WriteAllText(Sidecar, legacy.ToJsonString());
        Assert.DoesNotContain(DaiocrValidator.ValidateFile(Sidecar), i => i.IsError);
        Assert.Contains(DaiocrValidator.ValidateFileStrict(Sidecar, ok), i => i.IsError);
    }
}
