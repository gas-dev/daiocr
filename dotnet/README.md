# Duevio.Daiocr — .NET connector (C# and VB.NET)

Typed model, reader, writer with history, validator and CSV export for [`.daiocr`](../SPEC.md) files.
The library targets **.NET Standard 2.0**: it works in Visual Studio with C# and Visual Basic, on
.NET Framework 4.6.1+ and every modern .NET. Its only dependency is `System.Text.Json`.

| Project | What it is |
|---|---|
| [src/Duevio.Daiocr](src/Duevio.Daiocr) | The library |
| [samples/VbReader](samples/VbReader/Program.vb) | **Visual Basic** console: reads a folder, typed data, validation, CSV export |
| [samples/CsReader](samples/CsReader/Program.cs) | **C#** console: which documents mention a person or a company? |
| [tests/Duevio.Daiocr.Tests](tests/Duevio.Daiocr.Tests) | xUnit tests run against every file in [`examples/`](../examples) |

Open `Duevio.Daiocr.sln` in Visual Studio, or from the command line:

```
dotnet test Duevio.Daiocr.sln
dotnet run --project samples/VbReader -- ../examples
dotnet run --project samples/CsReader -- ../examples "MARIO ROSSI"
```

To use it in your own project: add a project reference to `src/Duevio.Daiocr/Duevio.Daiocr.csproj`
(or `dotnet pack` it and reference the package).

## Visual Basic

```vb
Imports Duevio.Daiocr

Dim doc As DaiocrDocument = DaiocrFiles.Load("C:\scans\id_card.pdf")   ' original or .daiocr path

Console.WriteLine($"{doc.TypeId} {doc.DocumentType.Name}: {doc.Summary}")

For Each person In doc.KeyEntities.Persons
    Console.WriteLine($"{person.FullName} {String.Join(",", person.Roles)} TIN={person.Identifier("TIN")}")
Next

If doc.IsIdentityDocument Then
    Console.WriteLine($"Expires {doc.Identity.Document.ExpiryDate}")
End If

Console.WriteLine(doc.Status("data.holder.birth_place"))   ' present | absent | illegible | probably_illegible
```

## C#

```csharp
using Duevio.Daiocr;

foreach (var doc in DaiocrFiles.LoadFolder(@"C:\scans"))          // *.daiocr.old* history is skipped
{
    var errors = DaiocrValidator.Validate(doc).Where(i => i.IsError);
    var company = doc.Company;                                     // typed, null unless a registry extract
    Console.WriteLine($"{doc.Source.FileName}: {doc.TypeId} {company?.Company.Name}");
}

DaiocrRecord.ExportCsv(DaiocrFiles.LoadFolder(@"C:\scans"), @"C:\scans\index.csv");
```

## Writing

```csharp
doc.Source = DaiocrFiles.MakeSource(@"C:\scans\scan.pdf", pageCount: 3);   // name, MIME, size, SHA-256
DaiocrFiles.Save(doc, @"C:\scans\scan.pdf", maxHistory: 10);
// existing scan.pdf.daiocr -> scan.pdf.daiocr.oldN, revision + 1, UTF-8 without BOM, LF
```

`DaiocrFiles.Save(string json, ...)` accepts raw JSON too, e.g. the output of an AI model assembled with the
[AI kit](../ai/). Keys unknown to the library are preserved on read and written back.

## API at a glance

| Type | Purpose |
|---|---|
| `DaiocrDocument` | The file: `Source`, `Processing`, `DocumentType`, `Documents`, `KeyEntities`, `Data`, `Pages`, `UnreadableFields`, `Warnings`; helpers `Identity`, `Company`, `Get(path)`, `Status(path)`, `PageText(n)`, `FullText`, `Step(name)`, `IsCompleted(step)`, `IncompleteSteps` |
| `DaiocrFiles` | `Load`, `LoadFolder`, `FindSidecars`, `HistoryFiles`, `Save`, `MakeSource`, `VerifySource`, `SidecarPath`, `OriginalPath` |
| `DaiocrValidator` | Spec rules: structure, pages, registry, multiple documents, unreadable fields, processing steps, file name; `ValidateFileStrict` with your JSON Schema validator |
| `DaiocrMigration` | `CurrentVersion`, `SupportedVersions`, `Migrate(JsonObject)`, `MigrateFile(path)` — 0.1 files are also converted automatically by `Load` (`doc.OriginalVersion`) |
| `DocumentTypeRegistry` | `Default` (bundled), `Get(id)`, `Lookup(category, subtype)`, `TypeIdFor` |
| `DaiocrRecord` | `From(doc)` flat row, `ExportCsv` |
| `DaiocrJson` | `Options`, `Parse`, `Serialize`, `SchemaJson` (current schema), `SchemaFor(version)` |

`DaiocrValidator` checks the rules that matter in practice; for exhaustive JSON Schema validation pass
`DaiocrJson.SchemaFor(doc.OriginalVersion ?? doc.DaiocrVersion)` to any JSON Schema 2020-12 validator, or use the Python CLI (`daiocr validate`).
`DaiocrValidator.ValidateFileStrict(path, (json, schema) => messages, checkSource: true)` combines the two: any check that
cannot run is an error, and the original must match its SHA-256.
