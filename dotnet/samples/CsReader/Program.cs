// Search a folder of .daiocr files: which documents mention a person or a company? — C# sample.
//
//   dotnet run --project samples/CsReader -- ../examples "Mario Rossi"

using Duevio.Daiocr;

string folder = args.Length > 0 ? args[0] : ".";
string query = args.Length > 1 ? args[1] : "Mario Rossi";

var hits =
    from doc in DaiocrFiles.LoadFolder(folder)
    let persons = doc.KeyEntities.Persons.Where(p => p.FullName.Contains(query, StringComparison.OrdinalIgnoreCase))
    let orgs = doc.KeyEntities.Organizations.Where(o => o.Name.Contains(query, StringComparison.OrdinalIgnoreCase))
    where persons.Any() || orgs.Any()
    select new
    {
        doc.Source.FileName,
        doc.TypeId,
        TypeName = doc.DocumentType.Name,
        Roles = persons.SelectMany(p => p.Roles).Concat(orgs.SelectMany(o => o.Roles)).Distinct(),
        Pages = persons.SelectMany(p => p.Pages).Concat(orgs.SelectMany(o => o.Pages)).Distinct().OrderBy(n => n),
    };

Console.WriteLine($"Documents mentioning \"{query}\":");
foreach (var h in hits)
    Console.WriteLine($"  {h.FileName,-40} [{h.TypeId} {h.TypeName}] roles: {string.Join(", ", h.Roles)}; pages {string.Join(",", h.Pages)}");
