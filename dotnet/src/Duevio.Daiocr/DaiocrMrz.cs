using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace Duevio.Daiocr
{
    /// <summary>
    /// Machine-readable zone (ICAO Doc 9303): check digits and comparison with the visual zone. Builds the
    /// <c>data.document.mrz_check</c> object of DAIOCR 0.3 (SPEC §6.1). Same rules as the Python <c>daiocr.mrz</c>.
    /// </summary>
    public static class DaiocrMrz
    {
        private static readonly Regex Alphabet = new Regex("^[A-Z0-9<]+$");

        /// <summary>ICAO 9303-3 §4.9: weights 7, 3, 1; A=10 … Z=35; "&lt;" = 0. Null for other characters.</summary>
        public static string? CheckDigit(string value)
        {
            if (string.IsNullOrEmpty(value) || !Alphabet.IsMatch(value)) return null;
            int total = 0;
            for (int i = 0; i < value.Length; i++)
            {
                char c = value[i];
                int v = c == '<' ? 0 : char.IsDigit(c) ? c - '0' : c - 'A' + 10;
                total += v * new[] { 7, 3, 1 }[i % 3];
            }
            return (total % 10).ToString(CultureInfo.InvariantCulture);
        }

        private static bool Ok(string field, char digit) =>
            (digit == '<' && field.Trim('<').Length == 0) || CheckDigit(field) == digit.ToString();

        private sealed class Parsed
        {
            public string Format = "";
            public string Number = "", Birth = "", Sex = "", Expiry = "", Names = "";
            public List<(string Name, bool Ok)> Checks = new List<(string, bool)>();
        }

        private static Parsed? Parse(string mrz)
        {
            var rows = mrz.Split('\n').Select(r => Regex.Replace(r, @"\s+", "")).Where(r => r.Length > 0).ToList();
            // Name rows carry no check digit: trailing "<" fillers the reader dropped are restored.
            if (rows.Count == 3 && rows[0].Length == 30 && rows[1].Length == 30 && rows[2].Length >= 25 && rows[2].Length < 30)
                rows[2] = rows[2].PadRight(30, '<');
            if (rows.Count == 2 && (rows[1].Length == 36 || rows[1].Length == 44) && rows[0].Length >= rows[1].Length - 8 && rows[0].Length < rows[1].Length)
                rows[0] = rows[0].PadRight(rows[1].Length, '<');
            if (rows.Count == 3 && rows.All(r => r.Length == 30))
            {
                string a = rows[0], b = rows[1], c = rows[2];
                string number = a.Substring(5, 9); char numberCd = a[14];
                if (numberCd == '<')
                {
                    var tail = Regex.Match(a.Substring(15) + "<", "^([A-Z0-9]+?)([0-9])<");
                    if (tail.Success) { number += tail.Groups[1].Value; numberCd = tail.Groups[2].Value[0]; }
                }
                var p = new Parsed { Format = "TD1", Number = number, Birth = b.Substring(0, 6), Sex = b.Substring(7, 1),
                                     Expiry = b.Substring(8, 6), Names = c };
                p.Checks.Add(("document_number", Ok(number, numberCd)));
                p.Checks.Add(("birth_date", Ok(b.Substring(0, 6), b[6])));
                p.Checks.Add(("expiry_date", Ok(b.Substring(8, 6), b[14])));
                p.Checks.Add(("composite", Ok(a.Substring(5, 25) + b.Substring(0, 7) + b.Substring(8, 7) + b.Substring(18, 11), b[29])));
                return p;
            }
            if (rows.Count == 2 && rows[0].Length == rows[1].Length && (rows[0].Length == 36 || rows[0].Length == 44))
            {
                string a = rows[0], b = rows[1];
                bool td3 = a.Length == 44;
                var p = new Parsed { Format = td3 ? "TD3" : "TD2", Number = b.Substring(0, 9), Birth = b.Substring(13, 6),
                                     Sex = b.Substring(20, 1), Expiry = b.Substring(21, 6), Names = a.Substring(5) };
                p.Checks.Add(("document_number", Ok(b.Substring(0, 9), b[9])));
                p.Checks.Add(("birth_date", Ok(b.Substring(13, 6), b[19])));
                p.Checks.Add(("expiry_date", Ok(b.Substring(21, 6), b[27])));
                if (td3)
                {
                    p.Checks.Add(("optional_data", Ok(b.Substring(28, 14), b[42])));
                    p.Checks.Add(("composite", Ok(b.Substring(0, 10) + b.Substring(13, 7) + b.Substring(21, 22), b[43])));
                }
                else
                {
                    p.Checks.Add(("composite", Ok(b.Substring(0, 10) + b.Substring(13, 7) + b.Substring(21, 14), b[35])));
                }
                return p;
            }
            return null;
        }

        private static string Plain(JsonNode? value)
        {
            string s = value?.GetValueKind() == System.Text.Json.JsonValueKind.String ? (string)value! : "";
            var sb = new StringBuilder();
            foreach (char ch in s.Normalize(NormalizationForm.FormKD))
            {
                char u = char.ToUpperInvariant(ch);
                if ((u >= 'A' && u <= 'Z') || (u >= '0' && u <= '9')) sb.Append(u);
            }
            return sb.ToString();
        }

        private static string? Yymmdd(JsonNode? value)
        {
            string s = value?.GetValueKind() == System.Text.Json.JsonValueKind.String ? (string)value! : "";
            var m = Regex.Match(s, @"^\d{2}(\d{2})-(\d{2})-(\d{2})$");
            return m.Success ? m.Groups[1].Value + m.Groups[2].Value + m.Groups[3].Value : null;
        }

        /// <summary>The <c>mrz_check</c> object for <c>data.document</c>; null when <paramref name="mrz"/> is empty.</summary>
        public static JsonObject? Check(string? mrz, JsonObject? document, JsonObject? holder)
        {
            if (string.IsNullOrWhiteSpace(mrz)) return null;
            var parsed = Parse(mrz!);
            var result = new JsonObject
            {
                ["format"] = parsed?.Format ?? "other",
                ["check_digits"] = "invalid",
                ["failed_checks"] = new JsonArray(),
                ["visual_zone"] = "not_compared",
                ["mismatched_fields"] = new JsonArray(),
            };
            if (parsed == null) return result;
            var failed = parsed.Checks.Where(c => !c.Ok).Select(c => c.Name).ToList();
            foreach (var f in failed) ((JsonArray)result["failed_checks"]!).Add(f);
            if (failed.Count > 0) return result;
            result["check_digits"] = "valid";

            string surname = parsed.Names.Replace('0', 'O');
            int sep = surname.IndexOf("<<", StringComparison.Ordinal);
            surname = (sep >= 0 ? surname.Substring(0, sep) : surname).Replace("<", "");
            string? holderSex = (string?)(holder?["sex"] is JsonValue v && v.TryGetValue<string>(out var sx) ? sx : null);
            var pairs = new List<(string Field, string? Mrz, string? Visual)>
            {
                ("number", parsed.Number.Replace("<", ""), Plain(document?["number"])),
                ("birth_date", parsed.Birth, Yymmdd(holder?["birth_date"])),
                ("expiry_date", parsed.Expiry, Yymmdd(document?["expiry_date"])),
                ("surname", surname, Plain(holder?["surname"])),
                ("sex", parsed.Sex == "M" || parsed.Sex == "F" ? parsed.Sex : null,
                        holderSex == "M" || holderSex == "F" ? holderSex : null),
            };
            bool compared = false;
            foreach (var (field, mrzValue, visual) in pairs)
            {
                if (string.IsNullOrEmpty(mrzValue) || string.IsNullOrEmpty(visual) || mrzValue!.Contains('<')) continue;
                compared = true;
                bool same = field == "surname" ? visual!.StartsWith(mrzValue, StringComparison.Ordinal) : mrzValue == visual;
                if (!same) ((JsonArray)result["mismatched_fields"]!).Add(field);
            }
            if (compared) result["visual_zone"] = ((JsonArray)result["mismatched_fields"]!).Count > 0 ? "mismatch" : "match";
            return result;
        }
    }
}
