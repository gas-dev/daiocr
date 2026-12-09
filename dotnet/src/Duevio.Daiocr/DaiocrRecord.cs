using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;

namespace Duevio.Daiocr
{
    /// <summary>Flattens documents into rows for databases, spreadsheets and search indexes.</summary>
    /// <remarks>Same columns as the Python connector (<c>daiocr.export.RECORD_FIELDS</c>).</remarks>
    public static class DaiocrRecord
    {
        private const string Sep = "; ";

        public static readonly IReadOnlyList<string> Fields = new[]
        {
            "sidecar", "file_name", "sha256", "page_count", "generated_at", "revision",
            "type_id", "type_name", "category", "subtype", "label", "country", "confidence", "summary",
            "documents_count",
            "primary_persons", "primary_organizations", "persons", "organizations",
            "document_number", "issue_date", "expiry_date", "is_expired",
            "holder_full_name", "holder_birth_date", "holder_nationalities", "holder_tax_id",
            "company_name", "company_legal_form", "company_status", "company_vat", "company_tax_id",
            "company_registry_number", "company_euid", "company_lei", "company_city", "company_country",
            "unreadable_fields_count", "warning_codes",
            "daiocr_version", "incomplete_steps",
        };

        /// <summary>One ordered dictionary of the most useful values (type-specific columns are null for other types).</summary>
        public static IDictionary<string, object?> From(DaiocrDocument doc)
        {
            var r = Fields.ToDictionary(f => f, f => (object?)null);
            var dt = doc.DocumentType;
            r["sidecar"] = doc.FilePath;
            r["file_name"] = doc.Source.FileName;
            r["sha256"] = doc.Source.Sha256;
            r["page_count"] = doc.Source.PageCount;
            r["generated_at"] = doc.Processing.GeneratedAt;
            r["revision"] = doc.Processing.Revision;
            r["type_id"] = dt.TypeId;
            r["type_name"] = dt.Name;
            r["category"] = dt.Category;
            r["subtype"] = dt.Subtype;
            r["label"] = dt.Label;
            r["country"] = dt.Country;
            r["confidence"] = dt.Confidence;
            r["summary"] = doc.Summary;
            r["documents_count"] = Math.Max(1, doc.Documents.Count);
            r["primary_persons"] = string.Join(Sep, doc.PrimaryPersons.Select(p => p.FullName));
            r["primary_organizations"] = string.Join(Sep, doc.PrimaryOrganizations.Select(o => o.Name));
            r["persons"] = string.Join(Sep, doc.KeyEntities.Persons.Select(p => p.FullName));
            r["organizations"] = string.Join(Sep, doc.KeyEntities.Organizations.Select(o => o.Name));
            r["unreadable_fields_count"] = doc.UnreadableFields.Count;
            r["daiocr_version"] = doc.OriginalVersion ?? doc.DaiocrVersion;
            r["incomplete_steps"] = string.Join(Sep, doc.IncompleteSteps);
            r["warning_codes"] = string.Join(Sep, doc.Warnings.Where(w => w.Code != null).Select(w => w.Code).Distinct().OrderBy(c => c, StringComparer.Ordinal));

            var id = doc.Identity;
            if (id != null)
            {
                r["document_number"] = id.Document.Number;
                r["issue_date"] = id.Document.IssueDate;
                r["expiry_date"] = id.Document.ExpiryDate;
                r["is_expired"] = id.Document.IsExpired;
                r["holder_full_name"] = id.Holder.FullName;
                r["holder_birth_date"] = id.Holder.BirthDate;
                r["holder_nationalities"] = string.Join(Sep, id.Holder.Nationalities);
                r["holder_tax_id"] = id.Holder.Identifiers.FirstOrDefault(i => i.Scheme == "TIN")?.Value;
            }
            var co = doc.Company;
            if (co != null)
            {
                var c = co.Company;
                r["company_name"] = c.Name;
                r["company_legal_form"] = c.LegalForm;
                r["company_status"] = c.Status;
                r["company_vat"] = c.Identifier("VAT");
                r["company_tax_id"] = c.Identifier("TIN");
                r["company_registry_number"] = c.Identifier("COMPANY_REGISTRY_NUMBER");
                r["company_euid"] = c.Identifier("EUID");
                r["company_lei"] = c.Identifier("LEI");
                r["company_city"] = c.RegisteredOffice?.City;
                r["company_country"] = c.RegisteredOffice?.Country;
            }
            return r;
        }

        /// <summary>Write one CSV row per document (UTF-8 with BOM so Excel opens it correctly). Returns the row count.</summary>
        public static int ExportCsv(IEnumerable<DaiocrDocument> documents, string destination, char delimiter = ',')
        {
            int n = 0;
            using var w = new StreamWriter(destination, false, new UTF8Encoding(true));
            w.Write(string.Join(delimiter.ToString(), Fields) + "\r\n");
            foreach (var doc in documents)
            {
                var r = From(doc);
                w.Write(string.Join(delimiter.ToString(), Fields.Select(f => Escape(r[f], delimiter))) + "\r\n");
                n++;
            }
            return n;
        }

        private static string Escape(object? value, char delimiter)
        {
            string s = value switch
            {
                null => "",
                bool b => b ? "True" : "False",
                IFormattable f => f.ToString(null, CultureInfo.InvariantCulture),
                _ => value.ToString() ?? "",
            };
            return s.IndexOfAny(new[] { delimiter, '"', '\n', '\r' }) >= 0 ? "\"" + s.Replace("\"", "\"\"") + "\"" : s;
        }
    }
}
