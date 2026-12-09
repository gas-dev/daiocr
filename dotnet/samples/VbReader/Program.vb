' Read every .daiocr file of a folder, validate it and export a CSV — Visual Basic .NET sample.
'
'   dotnet run --project samples/VbReader -- ../examples

Imports System.IO
Imports System.Linq
Imports Duevio.Daiocr

Module Program

    Function Main(args As String()) As Integer
        Dim folder As String = If(args.Length > 0, args(0), ".")

        For Each doc As DaiocrDocument In DaiocrFiles.LoadFolder(folder)
            Console.WriteLine()
            Console.WriteLine($"{doc.Source.FileName}  [{doc.TypeId} {doc.DocumentType.Name}]")
            Console.WriteLine($"  {doc.Summary}")

            ' Key persons and organizations: always present, whatever the document type
            For Each person As KeyPerson In doc.KeyEntities.Persons
                Dim taxId As String = If(person.Identifier("TIN"), "-")
                Console.WriteLine($"  person: {person.FullName,-20} roles={String.Join(",", person.Roles)}  TIN={taxId}")
            Next
            For Each org As KeyOrganization In doc.KeyEntities.Organizations
                Console.WriteLine($"  organization: {org.Name,-20} VAT={If(org.Identifier("VAT"), "-")}")
            Next

            ' Format 0.2: empty results mean "nothing found" only if their step is completed
            If doc.IncompleteSteps.Count > 0 Then
                Console.WriteLine($"  incomplete steps: {String.Join(", ", doc.IncompleteSteps)}")
            End If

            ' Typed data by category (only when the data step was completed)
            If Not doc.IsCompleted("data") Then
                Console.WriteLine($"  data: {doc.Step("data").Status}")
            ElseIf doc.IsIdentityDocument Then
                Dim id As IdentityData = doc.Identity
                Dim state As String = If(id.Document.IsExpired.GetValueOrDefault(), "EXPIRED", "valid")
                Console.WriteLine($"  document no. {id.Document.Number}, expires {id.Document.ExpiryDate} ({state})")
            ElseIf doc.IsCompanyRegistryExtract Then
                Dim company As CompanyData = doc.Company
                Console.WriteLine($"  company: {company.Company.Name} — {company.Company.Status}, VAT {company.Company.Identifier("VAT")}")
            End If
            If doc.IsMultipleDocuments Then
                For Each part As DocumentPart In doc.Documents
                    Console.WriteLine($"  part pages {String.Join(",", part.Pages)}: [{part.DocumentType.TypeId}] {part.Description}")
                Next
            End If

            ' Why a value is missing: absent, illegible or probably illegible
            For Each kv In doc.UnreadableFields
                Console.WriteLine($"  ! {kv.Key} is {kv.Value}")
            Next

            ' Validation
            Dim errors = DaiocrValidator.Validate(doc, Nothing, doc.FilePath).Where(Function(i) i.IsError).ToList()
            Console.WriteLine(If(errors.Count = 0, "  valid", "  INVALID: " & String.Join("; ", errors)))
        Next

        Dim csv As String = Path.Combine(Path.GetTempPath(), "daiocr-export.csv")
        Dim rows As Integer = DaiocrRecord.ExportCsv(DaiocrFiles.LoadFolder(folder), csv)
        Console.WriteLine()
        Console.WriteLine($"{rows} rows exported to {csv}")
        Return 0
    End Function

End Module
