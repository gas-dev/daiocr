using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace Duevio.Daiocr
{
    /// <summary>File-system rules of the format: naming, discovery, history (SPEC §3, §3.1), load and save.</summary>
    public static class DaiocrFiles
    {
        public const string Suffix = ".daiocr";
        private static readonly Regex History = new Regex(@"^(?<base>.+\.daiocr)\.old(?<n>[1-9][0-9]*)$", RegexOptions.Compiled);
        private static readonly UTF8Encoding Utf8NoBom = new UTF8Encoding(false);

        // ------------------------------------------------------------------ naming
        public static bool IsSidecar(string path) => path.EndsWith(Suffix, StringComparison.Ordinal);

        public static bool IsHistoryFile(string path) => History.IsMatch(Path.GetFileName(path));

        /// <summary><c>scan.pdf</c> → <c>scan.pdf.daiocr</c>; a sidecar path is returned unchanged.</summary>
        public static string SidecarPath(string original) => IsSidecar(original) ? original : original + Suffix;

        /// <summary><c>scan.pdf.daiocr</c> → <c>scan.pdf</c>.</summary>
        public static string OriginalPath(string sidecar) =>
            IsSidecar(sidecar) ? sidecar.Substring(0, sidecar.Length - Suffix.Length)
                               : throw new ArgumentException("not a .daiocr file: " + sidecar);

        /// <summary>History files of a document, oldest first.</summary>
        public static IReadOnlyList<string> HistoryFiles(string originalOrSidecar)
        {
            string sc = SidecarPath(originalOrSidecar);
            string dir = Path.GetDirectoryName(Path.GetFullPath(sc)) ?? ".";
            string name = Path.GetFileName(sc);
            if (!Directory.Exists(dir)) return Array.Empty<string>();
            return Directory.EnumerateFiles(dir)
                .Select(f => (path: f, m: History.Match(Path.GetFileName(f))))
                .Where(x => x.m.Success && x.m.Groups["base"].Value == name)
                .OrderBy(x => int.Parse(x.m.Groups["n"].Value))
                .Select(x => x.path)
                .ToList();
        }

        /// <summary>Every valid sidecar in a folder (history files are skipped), sorted by path.</summary>
        public static IEnumerable<string> FindSidecars(string folder, bool recursive = true) =>
            Directory.EnumerateFiles(folder, "*" + Suffix, recursive ? SearchOption.AllDirectories : SearchOption.TopDirectoryOnly)
                     .Where(IsSidecar) // the pattern alone would also match *.daiocr.old1 on some platforms
                     .OrderBy(p => p, StringComparer.Ordinal);

        // ------------------------------------------------------------------ reading
        /// <summary>Load a sidecar; <paramref name="path"/> may be the original document or the sidecar.</summary>
        public static DaiocrDocument Load(string path)
        {
            string sc = SidecarPath(path);
            var doc = DaiocrJson.Parse(File.ReadAllText(sc, Encoding.UTF8));
            doc.FilePath = sc;
            return doc;
        }

        public static IEnumerable<DaiocrDocument> LoadFolder(string folder, bool recursive = true) =>
            FindSidecars(folder, recursive).Select(Load);

        // ------------------------------------------------------------------ writing
        public static string Sha256Of(string path)
        {
            using var sha = SHA256.Create();
            using var stream = File.OpenRead(path);
            return string.Concat(sha.ComputeHash(stream).Select(b => b.ToString("x2")));
        }

        /// <summary>Build the <c>source</c> block (SPEC §5.1) from the original file on disk.</summary>
        public static Source MakeSource(string original, int pageCount, string? mimeType = null)
        {
            var info = new FileInfo(original);
            return new Source
            {
                FileName = info.Name,
                MimeType = mimeType ?? GuessMime(info.Extension),
                SizeBytes = info.Length,
                Sha256 = Sha256Of(original),
                PageCount = pageCount,
            };
        }

        /// <summary>Write the sidecar of <paramref name="original"/> following SPEC §3.1 and return its path.</summary>
        /// <param name="keepHistory">Rename an existing sidecar to <c>.daiocr.oldN</c> instead of overwriting it.</param>
        /// <param name="maxHistory">Keep only the N most recent history files.</param>
        /// <param name="setRevision">Set <c>processing.revision</c> to the previous revision + 1.</param>
        public static string Save(DaiocrDocument document, string original, bool keepHistory = true, int? maxHistory = null, bool setRevision = true) =>
            Save(DaiocrJson.Serialize(document), original, keepHistory, maxHistory, setRevision);

        /// <summary>Same as the other overload, for a document already serialized to JSON (e.g. a model's output after assembly).</summary>
        public static string Save(string json, string original, bool keepHistory = true, int? maxHistory = null, bool setRevision = true)
        {
            var node = JsonNode.Parse(json) as JsonObject ?? throw new ArgumentException("a .daiocr document must be a JSON object");
            string sc = SidecarPath(original);
            bool exists = File.Exists(sc);

            if (setRevision)
            {
                int rev = exists ? Math.Max(PreviousRevision(sc), HistoryFiles(sc).Count) + 1 : 1;
                if (node["processing"] is JsonObject processing) processing["revision"] = rev;
                else node["processing"] = new JsonObject { ["revision"] = rev };
            }

            if (exists && keepHistory)
            {
                var olds = HistoryFiles(sc);
                int last = olds.Count == 0 ? 0 : int.Parse(History.Match(Path.GetFileName(olds[olds.Count - 1])).Groups["n"].Value);
                File.Move(sc, sc + ".old" + (last + 1));
                if (maxHistory.HasValue)
                {
                    olds = HistoryFiles(sc);
                    foreach (var old in olds.Take(Math.Max(0, olds.Count - maxHistory.Value))) File.Delete(old);
                }
            }

            string tmp = sc + ".tmp-" + Guid.NewGuid().ToString("N");
            File.WriteAllText(tmp, node.ToJsonString(DaiocrJson.Options) + "\n", Utf8NoBom);
            if (File.Exists(sc)) File.Delete(sc);
            File.Move(tmp, sc);
            return sc;
        }

        private static int PreviousRevision(string sc)
        {
            try { return (int?)JsonNode.Parse(File.ReadAllText(sc))?["processing"]?["revision"] ?? 0; }
            catch (Exception) { return 0; }
        }

        private static string GuessMime(string extension)
        {
            switch (extension.ToLowerInvariant())
            {
                case ".pdf": return "application/pdf";
                case ".jpg": case ".jpeg": return "image/jpeg";
                case ".png": return "image/png";
                case ".tif": case ".tiff": return "image/tiff";
                case ".heic": return "image/heic";
                case ".webp": return "image/webp";
                default: return "application/octet-stream";
            }
        }
    }
}
