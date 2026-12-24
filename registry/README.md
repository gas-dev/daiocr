# Document type registry

The universal, public list of document types a `.daiocr` file can declare.
Every type has a **stable numeric ID** (`type_id`) that is written in the file
(`document_type.type_id`), so a reader can recognize the document with a single number.

- Source of truth: [document-types.json](document-types.json) (machine-readable).
- Its schema: [../schema/document-types.schema.json](../schema/document-types.schema.json).
- The tables below are a readable copy of that file.

## Backward compatibility rules

The registry only **grows**: a file written today must stay readable with every future registry.

1. **IDs are permanent.** A `type_id` is never deleted, never reused and never changes meaning.
   The same holds for `category` and `subtype` codes.
2. **New versions only add** types and categories.
3. **Retiring a type:** it stays in the registry with `status: "deprecated"` and `replaced_by` = the new ID.
   Old files keep the old ID and stay valid; new files use the new one.
   Example: if invoices get their own category and data profile in v0.2, `9003` becomes deprecated with
   `replaced_by` pointing to the new invoice ID.
4. **Unknown ID:** a reader that finds a `type_id` it does not know (file written with a newer registry)
   must not fail; it falls back on `category` and `subtype`, which are always written in the file too.
5. Every change increases `registry_version` by 1. `since` says in which spec version a type was added.
6. Names and descriptions are in English. `local_names` gives the usual name of the document in some
   countries (ISO 3166-1 alpha-2), as a help for recognition and training; it is not exhaustive.

## ID ranges

Each category has its own range of 1000 IDs. Ranges 3000–7999 are reserved for future categories.

| `category` | ID range | Data profile | Since |
|---|---|---|---|
| `unknown` | 0 | — (`data` = `null`) | 0.1 |
| `identity_document` | 1000–1999 | SPEC §6 | 0.1 |
| `company_registry_extract` | 2000–2999 | SPEC §7 | 0.1 |
| *(reserved)* | 3000–7999 | future categories | — |
| `multiple_documents` | 8000 | — (`data` = `null`) | 0.1 |
| `other` | 9000–9999 | — (`data` = `null`) | 0.1 |

Within a category, `x999` is the "other … document" of that category; `9000` means "other, not in the registry":
the file then keeps the free `snake_case` name in `subtype`.

## Types (registry_version 2, spec 0.2)

| `type_id` | `category` | `subtype` | Name | Local names | Since | Status |
|---|---|---|---|---|---|---|
| 0 | `unknown` | `null` | Unknown document | — | 0.1 | active |
| 1001 | `identity_document` | `passport` | Passport | IT: Passaporto, DE: Reisepass, AT: Reisepass, CH: Pass / Passeport / Passaporto, LI: Reisepass, FR: Passeport, BE: Passeport / Paspoort / Reisepass, LU: Passeport, NL: Paspoort, ES: Pasaporte, PT: Passaporte, IE: Pas / Passport, MT: Passaport, PL: Paszport, CZ: Cestovní pas, SK: Cestovný pas, HU: Útlevél, RO: Pașaport, BG: Паспорт, GR: Διαβατήριο, CY: Διαβατήριο, SI: Potni list, HR: Putovnica, SE: Pass, DK: Pas, FI: Passi, NO: Pass, IS: Vegabréf, EE: Pass, LV: Pase, LT: Pasas | 0.1 | active |
| 1002 | `identity_document` | `identity_card` | Identity card | IT: Carta d'identità, DE: Personalausweis, AT: Personalausweis, CH: Identitätskarte / Carte d'identité / Carta d'identità, LI: Identitätskarte, FR: Carte nationale d'identité, BE: Carte d'identité / Identiteitskaart / Personalausweis, LU: Carte d'identité, NL: Identiteitskaart, ES: Documento nacional de identidad, PT: Cartão de Cidadão, MT: Karta tal-Identità, PL: Dowód osobisty, CZ: Občanský průkaz, SK: Občiansky preukaz, HU: Személyazonosító igazolvány, RO: Carte de identitate, BG: Лична карта, GR: Δελτίο Αστυνομικής Ταυτότητας / Δελτίο Ταυτότητας, CY: Δελτίο Ταυτότητας, SI: Osebna izkaznica, HR: Osobna iskaznica, SE: Identitetskort, FI: Henkilökortti, NO: Nasjonalt ID-kort, IS: Nafnskírteini, EE: Isikutunnistus, LV: Personas apliecība, LT: Asmens tapatybės kortelė | 0.1 | active |
| 1003 | `identity_document` | `driving_licence` | Driving licence | IT: Patente di guida, DE: Führerschein, FR: Permis de conduire, ES: Permiso de conducción | 0.1 | active |
| 1004 | `identity_document` | `residence_permit` | Residence permit | IT: Permesso di soggiorno / Carta di soggiorno, DE: Aufenthaltstitel / Aufenthaltskarte, AT: Aufenthaltstitel / Aufenthaltskarte, CH: Ausländerausweis / Livret pour étrangers / Libretto per stranieri, LI: Aufenthaltsbewilligung, FR: Titre de séjour / Carte de séjour, BE: Titre de séjour / Verblijfstitel, LU: Titre de séjour, NL: Verblijfsvergunning / Verblijfsdocument, ES: Tarjeta de residencia / Tarjeta de identidad de extranjero (TIE), PT: Título de residência / Cartão de residência, IE: Irish Residence Permit / Residence card, MT: Permess ta' residenza / Dokument ta' residenza, PL: Karta pobytu, CZ: Povolení k pobytu / Pobytová karta, SK: Povolenie na pobyt / Pobytový preukaz, HU: Tartózkodási engedély / Tartózkodási kártya, RO: Permis de ședere / Carte de rezidență, BG: Разрешение за пребиваване / Удостоверение за пребиваване, GR: Άδεια διαμονής, CY: Άδεια διαμονής, SI: Dovoljenje za prebivanje, HR: Dozvola boravka, SE: Uppehållstillstånd / Uppehållskort, DK: Opholdstilladelse / Opholdskort, FI: Oleskelulupa / Oleskelukortti, NO: Oppholdstillatelse / Oppholdskort, IS: Dvalarleyfi, EE: Elamisluba, LV: Uzturēšanās atļauja, LT: Leidimas gyventi | 0.1 | active |
| 1005 | `identity_document` | `tax_id_card` | Tax identification card | IT: Tessera sanitaria / Tessera codice fiscale, ES: Tarjeta de identificación fiscal, PT: Cartão de contribuinte | 0.3 | active |
| 1999 | `identity_document` | `other_identity` | Other identity document | — | 0.1 | active |
| 2001 | `company_registry_extract` | `registry_extract` | Company registry extract | IT: Visura camerale, DE: Handelsregisterauszug, AT: Firmenbuchauszug, CH: Handelsregisterauszug / Extrait du registre du commerce, FR: Extrait Kbis, BE: Extrait BCE / Uittreksel KBO, LU: Extrait RCS, NL: Uittreksel Handelsregister KvK, ES: Nota simple mercantil, PT: Certidão permanente, GB: Companies House company details / filing history, IE: CRO company printout, MT: MBR company details / involvements, PL: Odpis z KRS, CZ: Výpis z obchodního rejstříku, SK: Výpis z obchodného registra, HU: Cégkivonat, RO: Certificat constatator ONRC, BG: Удостоверение за актуално състояние, GR: Πιστοποιητικό ΓΕΜΗ, CY: Πιστοποιητικό Εταιρείας / Certificate of registered office, directors and shareholders, SI: Izpis iz sodnega registra, HR: Izvadak iz sudskog registra, SE: Registreringsbevis, DK: CVR-udskrift, FI: Kaupparekisteriote, NO: Firmaattest, EE: Äriregistri registrikaart, LV: Uzņēmumu reģistra izziņa, LT: Juridinių asmenų registro išrašas | 0.1 | active |
| 2002 | `company_registry_extract` | `beneficial_ownership_extract` | Beneficial ownership extract | IT: Visura titolare effettivo, DE: Transparenzregisterauszug | 0.1 | active |
| 2003 | `company_registry_extract` | `articles_of_association` | Articles of association | IT: Atto costitutivo / Statuto, DE: Gesellschaftsvertrag / Satzung, AT: Gesellschaftsvertrag / Satzung, CH: Statuten / Statuts, FR: Statuts, BE: Statuts / Statuten, LU: Statuts, NL: Akte van oprichting / Statuten, ES: Escritura de constitución / Estatutos sociales, PT: Pacto social / Estatutos, GB: Memorandum and Articles of Association, IE: Constitution (Memorandum and Articles of Association), MT: Memorandum and Articles of Association, CY: Memorandum and Articles of Association, PL: Umowa spółki / Statut, CZ: Společenská smlouva / Stanovy, RO: Act constitutiv, GR: Καταστατικό, SE: Bolagsordning, DK: Vedtægter, FI: Yhtiöjärjestys, NO: Vedtekter | 0.3 | active |
| 2999 | `company_registry_extract` | `other_company_document` | Other company registry document | — | 0.1 | active |
| 8000 | `multiple_documents` | `null` | Multiple documents | — | 0.1 | active |
| 9000 | `other` | *(free name)* | Other (not in registry) | — | 0.1 | active |
| 9001 | `other` | `contract` | Contract | IT: Contratto, DE: Vertrag, FR: Contrat, ES: Contrato | 0.1 | active |
| 9002 | `other` | `newspaper_article` | Newspaper article | IT: Articolo di giornale, DE: Zeitungsartikel, FR: Article de presse, ES: Artículo de prensa | 0.1 | active |
| 9003 | `other` | `invoice` | Invoice | IT: Fattura, DE: Rechnung, FR: Facture, ES: Factura | 0.1 | active |
| 9004 | `other` | `cover_letter` | Cover letter | IT: Lettera di accompagnamento, DE: Anschreiben, FR: Lettre d'accompagnement | 0.1 | active |
| 9005 | `other` | `letter` | Letter | IT: Lettera, DE: Brief, FR: Lettre, ES: Carta | 0.1 | active |

## Name transliteration table

[name-transliteration.json](name-transliteration.json) turns a printed name into the plain form of DAIOCR 0.4
(SPEC §8.5): ICAO Doc 9303 Part 3 for Latin letters and Cyrillic, ELOT 743 for Greek, and the Unicode ranges used to
name the script (ISO 15924). The Python and .NET libraries read it; `table_version` grows by 1 at every change, and a
change never alters the plain form of a name the previous table could already convert.
