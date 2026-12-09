<div align="center">

# DAIOCR

### Lo standard aperto che rende comprensibile ogni documento scansionato — a persone, programmi e intelligenza artificiale.

**`.daiocr`** · formato sidecar Duevio AI OCR · a cura del **Dipartimento AI di Duevio**

[English](README.md) · [Specifica](SPEC.md) · [Istruzioni per le IA](ai/INSTRUCTIONS.md) · [Tipi di documento](registry/) · [Esempi](examples/)

</div>

## Perché nasce DAIOCR

Ogni banca, istituto di pagamento, istituto di moneta elettronica e società finanziaria soggetta alla normativa
antiriciclaggio (AML) custodisce lo stesso tesoro, chiuso a chiave: migliaia — spesso milioni — di documenti
scansionati. Carte d'identità, passaporti, visure camerali, dichiarazioni di titolarità effettiva, contratti.
Vanno conservati, eppure oggi sono quasi inutilizzabili: pixel che ogni sistema, ogni analista e ogni modello di IA
deve rileggere da capo, ogni volta.

DAIOCR nasce da anni di lavoro sul campo nell'antiriciclaggio, attorno a un'idea semplice:
**leggere ogni documento una volta sola — e usarlo per sempre.**

- **Gli originali diventano l'audit trail.** Le scansioni restano dove la legge le vuole, intatte, per ispezioni e
  contestazioni. Il lavoro di tutti i giorni si sposta sul file `.daiocr`.
- **Circa 100 volte più leggero.** 5.000 documenti (≈75.000 pagine) passano da ~16 GB di scansioni a ~180 MB di file
  `.daiocr`, ~36 MB compressi (stima). Un intero archivio sta in memoria, su un portatile, in un solo backup.
- **OCR e IA si pagano una volta, non per sempre.** Decine di ore di OCR e decine di milioni di token si spendono una
  volta sola; ogni ricerca, controllo o domanda all'IA successiva legge testo e dati strutturati, non immagini.
- **Pensato per i RAG documentali.** Testo pulito, tipo di documento, riassunto, persone e società chiave,
  identificativi: esattamente ciò che serve a un'IA con recupero documentale, pronto da indicizzare.
- **Vere analisi di rischio, in profondità.** Con tutti i documenti dei clienti nella stessa forma, persone, società,
  amministratori e titolari si incrociano sull'intero archivio — l'analisi ampia e profonda che l'antiriciclaggio
  ha sempre chiesto e raramente avuto.
- **Sistemi piccoli, grandi risultati.** Il lavoro pesante è già fatto: server modesti e modelli piccoli possono
  eseguire milioni di controlli e automazioni che prima richiedevano infrastrutture costose.

Mancava uno standard aperto per farlo. **Ora c'è.**

*Ideato da [Germano Arnò](https://germanoarno.com/) · progettato e realizzato con il Dipartimento AI di Duevio.*

> **Stato: beta (formato 0.2).** Il formato è utilizzabile e ogni modifica include una migrazione automatica, ma può
> ancora evolvere; la prima versione stabile sarà indicata esplicitamente come *stable*.
> **Le nuove implementazioni devono usare sempre l'ultima versione** — vedi [VERSIONING.md](VERSIONING.md) (in inglese).

---

Ogni organizzazione conserva migliaia di PDF e foto: carte d'identità, passaporti, visure camerali, contratti, lettere.
Per un computer sono solo pixel. Ogni sistema che li usa rifà l'OCR, ri-indovina il tipo, ri-estrae gli stessi nomi
e salva il risultato a modo suo.

**DAIOCR risolve il problema.** Accanto a ogni scansione vive un piccolo file JSON aperto che dice una volta per tutte
**che documento è, di chi parla, cosa contiene e cosa c'è scritto in ogni pagina**:

```
scansioni/
├── carta_identita_rossi.pdf
└── carta_identita_rossi.pdf.daiocr   ← tipo · riassunto · persone e aziende chiave · dati strutturati · testo
```

Qualsiasi programma, database o agente IA può leggerlo **senza rifare l'OCR e senza aprire l'originale**.
L'abbiamo progettato in Duevio per la nostra analisi documentale, lo usiamo ogni giorno e lo pubblichiamo come
**standard aperto**, con l'augurio che anche altri lo adottino.

## Cosa offre

- **Un numero dice che documento è:** ogni tipo ha un ID permanente in un [registro pubblico](registry/)
  (1001 passaporto, 1002 carta d'identità, 1003 patente, 2001 visura camerale, 8000 più documenti…).
  Il registro cresce soltanto: i file scritti oggi restano validi per sempre.
- **Di chi parla, sempre:** `key_entities` elenca persone e aziende rilevanti di *ogni* documento, con ruoli,
  identificativi e pagine.
- **Dati strutturati europei:** documenti d'identità e visure camerali (Italia, Germania, Francia, Spagna…) con un
  unico profilo per categoria.
- **Onesto su ciò che non legge:** un valore mancante è `null` e `unreadable_fields` dice se è assente, illeggibile
  o probabilmente illeggibile. Il formato non inventa mai.
- **Fascicoli:** un PDF con più documenti viene descritto documento per documento, con le sue pagine.
- **Storico:** le rielaborazioni conservano le versioni precedenti come `.daiocr.old1`, `.old2`…
- **Pronto per l'IA:** [istruzioni](ai/INSTRUCTIONS.md) e [definizione del tool](ai/tool-definition.json) per far
  produrre file validi a qualunque modello; [AGENTS.md](AGENTS.md) e [llms.txt](llms.txt) per gli agenti.
- **Connettori pronti:** [Python](python/) e [.NET per C# e Visual Basic](dotnet/): lettura, validazione,
  scrittura con storico, esportazione CSV.

## Privacy

Questo repository **non contiene dati personali reali**: tutti gli esempi usano nomi segnaposto e identificativi
volutamente non validi.

## Chi siamo

DAIOCR è stato ideato da **[Germano Arnò](https://germanoarno.com/)** ed è progettato e mantenuto dal **Dipartimento AI di Duevio**
(vedi [AUTHORS.md](AUTHORS.md)). La documentazione tecnica completa è in inglese,
come tutto il protocollo: parti dal [README in inglese](README.md) e dalla [specifica](SPEC.md).

Licenza [Apache 2.0](LICENSE).
