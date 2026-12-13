# SaldoLens

**Deine Finanzen im Blick. Deine Daten bleiben bei dir.**

SaldoLens ist ein deutschsprachiges, lokales Finanzdashboard für Windows. Importiere deine DKB-Girokonto-Umsätze als CSV und sieh, wohin dein Geld fließt, welche Zahlungen wiederkehren und welche Buchungen noch zu prüfen sind.

[![CI](https://github.com/AndManGames/SaldoLens/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AndManGames/SaldoLens/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/AndManGames/SaldoLens?include_prereleases)](https://github.com/AndManGames/SaldoLens/releases)
[![Python-Version im CI-Workflow](https://img.shields.io/badge/dynamic/yaml?url=https%3A%2F%2Fraw.githubusercontent.com%2FAndManGames%2FSaldoLens%2Fmain%2F.github%2Fworkflows%2Fci.yml&query=%24.env.PYTHON_VERSION&label=Python&color=3776ab)](https://github.com/AndManGames/SaldoLens/blob/main/.github/workflows/ci.yml)
[![MIT-Lizenz](https://img.shields.io/github/license/AndManGames/SaldoLens)](LICENSE)

## Schnellstart unter Windows

Du brauchst **[Python 3.14](https://www.python.org/downloads/windows/)**, einen aktuellen Browser und einen beschreibbaren, privaten Ordner. Entpacke den Quellcode aus den [Releases](https://github.com/AndManGames/SaldoLens/releases) oder klone das Repository. Öffne PowerShell im Projektordner:

```powershell
py -3.14 app.py --init  # einmalig: leeren Bestand anlegen
py -3.14 app.py         # ab dann: normal starten
```

Öffne **[http://localhost:8765](http://localhost:8765)**. Für den Start brauchst du weder zusätzliche Python-Pakete noch Ollama. [Weitere Starthinweise](#installation-und-betrieb).

> **Privat und lokal:** SaldoLens speichert deine Daten in einer lokalen SQLite-Datei. Der Server lauscht nur auf `127.0.0.1`. Daten und Backups sind nicht verschlüsselt; nutze einen privaten, möglichst nicht synchronisierten Ordner und stelle die Anwendung nicht im Netz bereit. [Details zu Daten und Sicherheit](#datenschutz-und-sicherheit).

![SaldoLens-Übersicht mit Einnahmen, Haushaltsausgaben und Überschuss eines fiktiven Kontos](docs/images/dashboard-demo.png)

*Demo: 54 frei erfundene Buchungen auf einem fiktiven Testkonto. Die Aufnahme entstand in einer separaten temporären Installation.*

## Was SaldoLens kann

| Bereich | Was du damit tun kannst |
| --- | --- |
| **Import & Buchungen** | DKB-Exporte einlesen, mögliche Dubletten prüfen und Buchungen kategorisieren. |
| **Übersicht & Analysen** | Einnahmen, Ausgaben und Monatsdurchschnitte vergleichen; wiederkehrende Zahlungen und mögliche Verträge erkennen. |
| **Finanzassistent** | Kategorien, Umbuchungen und Erstattungen manuell prüfen; optional lokale KI-Vorschläge nutzen. |
| **Steuer & Korrekturen** | Steuerkennzeichen sammeln, Importe zurücknehmen und Buchungen aus dem Papierkorb wiederherstellen. Steuerkennzeichen sind eine Arbeitshilfe, keine Steuerberatung. |

## DKB-Import: Formate und Grenzen

| Getesteter DKB-Girokonto-Export | Erkennbar an | Zeichencodierung |
| --- | --- | --- |
| Aktuelles CSV-Format | `Girokonto` / `Buchungsdatum` | UTF-8, auch mit BOM |
| Älteres CSV-Format | `Kontonummer:` / `Buchungstag` | Windows-1252 |

Beide Formate verwenden **Semikolon und EUR**. Beim aktuellen Format werden nur gebuchte Umsätze gelesen. Andere Banken, andere DKB-Produkte, Fremdwährungen und beliebige Tabellen-CSV werden nicht unterstützt.

### Erster CSV-Import

1. Öffne die DKB-CSV bei Bedarf in einem Texteditor und vergleiche die Kopfzeilen mit der Tabelle oben. Fehlen die Kontodaten oder Spaltenüberschriften, lade den Originalexport erneut herunter.
2. Wähle **CSV importieren** und öffne die Datei. Die Meldung zeigt neue Buchungen, Dubletten und Fälle zur Prüfung. Unter **Buchungen → Papierkorb & Importe** findest du die Importhistorie.
3. Sind Fälle offen, öffne die [Detailprüfung im Finanzassistenten](http://localhost:8765/assistant) und wähle **Offen und einzeln zu klären**. Vergleiche bei einer möglichen Dublette die neue Zeile mit den Vergleichszeilen. Entscheide, ob du die neue Zeile als Dublette verwerfen oder als eigenständige Buchung übernehmen möchtest. Bei Unsicherheit kannst du den Fall zurückstellen.

Beispiel mit erfundenen Daten: Enthält dein erster Export nur eine gebuchte Zahlung über 12,34 € an den Testladen, erscheint eine neue Buchung. Beim erneuten Import derselben Datei bleibt es bei einer Buchung. [Datenschutz und Sicherheit](#datenschutz-und-sicherheit).

Zum Ausprobieren in einer frischen, wegwerfbaren Testinstallation liegt unter [`docs/examples/dkb-girokonto-demo.csv`](docs/examples/dkb-girokonto-demo.csv) ein vollständig synthetischer moderner DKB-Girokonto-Export mit fiktiven Kontodaten, Umlauten und Semikolons in Anführungszeichen bereit:

1. Klone oder entpacke eine **eigene, frische Kopie** des SaldoLens-Quellcodes (inkl. `app.py` und `docs/examples/dkb-girokonto-demo.csv`) in einen separaten Testordner — ein bloßer Wechsel des Arbeitsverzeichnisses trennt den Bestand nicht, da `.finance-review/review.sqlite3` neben der jeweiligen Quellcode-Kopie liegt.
2. Führe in dieser frischen Kopie `py -3.14 app.py --init` aus und starte die Demo mit `py -3.14 app.py`. Läuft bereits eine andere SaldoLens-Instanz, beende sie vorher oder starte die Demo auf einem anderen Port (z. B. `py -3.14 app.py --port 8766`) und öffne die vom Demo-Prozess ausgegebene URL im Browser.
3. Importiere über **CSV importieren** die Datei `docs/examples/dkb-girokonto-demo.csv` aus derselben Kopie.
4. Es werden genau **6 Buchungen** übernommen (bei erneutem Import derselben Datei bleiben es 6 Buchungen). Danach kannst du den kompletten Testordner einfach löschen.

Fehlende Exportmonate bedeuten nicht null Umsatz. Automatische Kategorien und erkannte Verträge sind Hinweise, keine bestätigten Zuordnungen.

## Optional: lokale KI mit Ollama

Import, manuelle Prüfung, Analysen, Steuer, Papierkorb und Sicherungen funktionieren **ohne KI**. Wenn du KI-Vorschläge nutzen möchtest:

1. Installiere [Ollama](https://ollama.com/download) und starte den Dienst.
2. Lade ein lokales Textmodell, zum Beispiel mit `ollama pull qwen3:4b`.
3. Wähle das Modell im Finanzassistenten. SaldoLens lädt keine Modelle automatisch und übernimmt KI-Vorschläge nicht als Freigaben.

SaldoLens verbindet sich mit Ollama nur über Loopback (Port `11447` oder unter Windows auch `11434`). Startet SaldoLens den Dienst selbst, setzt es `OLLAMA_NO_CLOUD=1`. Bei einem separat gestarteten Dienst bist du für dessen lokale Konfiguration verantwortlich. An Ollama gesendete Buchungstexte sind gefiltert, aber **nicht anonymisiert**. Modelle werden separat bereitgestellt und haben eigene Lizenzen (z. B. [Qwen3 4B](https://huggingface.co/Qwen/Qwen3-4B/blob/main/LICENSE)).

## Installation und Betrieb

Wenn `python` bereits Python 3.14 aufruft, kannst du `python` statt `py -3.14` verwenden. Beende SaldoLens mit `Ctrl+C`. Bei belegtem Port kannst du z. B. `py -3.14 app.py --port 8766` verwenden und `http://localhost:8766` öffnen.

`--init` ist nur für die Erstinstallation. Es überschreibt keinen vorhandenen Bestand und sucht keine CSVs. Fehlt bei einer bisherigen Installation der Prüfbestand, prüfe zuerst die Sicherungen.

## Datenschutz und Sicherheit

SaldoLens ist für **eine Person auf einem vertrauenswürdigen Rechner** gedacht. Es gibt keine Anmeldung gegen andere lokale Prozesse oder Nutzer. Nicht im LAN, per Portweiterleitung, Reverse Proxy oder öffentlich bereitstellen. Siehe [SECURITY.md](SECURITY.md) für die vertrauliche Meldung von Schwachstellen.

| Lokaler Pfad im Projektordner | Inhalt |
| --- | --- |
| `.finance-review/review.sqlite3` | Prüfbestand; kann Importherkunft und Original-CSV-Bytes enthalten |
| `.finance-review/backups/` | Automatische Sicherungen, auch vor Migrationen |
| `.finance-review/quality/` | KI-Artefakte |

Papierkorb und Import-Rücknahme blenden Buchungen aus; sie löschen keine Rohdaten. Checke keine Daten, Sicherungen oder KI-Artefakte ein und teile sie nicht in Issues oder Pull Requests.

### Backup und Wiederherstellung

Mit **Backup herunterladen** erstellst du eine konsistente Sicherung.
Die [Anleitung zur Wiederherstellung](docs/backup-restore.md) erklärt, wie du die
Sicherung in einer neuen Datei prüfst, und enthält ein Beispiel mit Testdaten.

## Contribute to SaldoLens · Contributors welcome!

**New to the project?** Start with a [good first issue](https://github.com/AndManGames/SaldoLens/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) or explore [help wanted tasks](https://github.com/AndManGames/SaldoLens/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22). Contributions to tests, documentation, accessibility and the Python/JavaScript codebase are welcome.

**Contributor communication is in English; the application UI remains in German.** You do not need a DKB account or German banking data to contribute. Please read [CONTRIBUTING.md](CONTRIBUTING.md), use only fully synthetic examples, and submit a focused pull request. [Report a bug or suggest a feature](https://github.com/AndManGames/SaldoLens/issues/new/choose). Report security vulnerabilities privately using [SECURITY.md](SECURITY.md).

## Mitmachen und Lizenz

Beiträge sind willkommen! GitHub-Issues, Pull Requests und Reviews werden auf Englisch geführt; die Benutzeroberfläche bleibt deutschsprachig. Einstieg und Regeln stehen in [CONTRIBUTING.md](CONTRIBUTING.md). Verwende ausschließlich vollständig erfundene Testdaten.

Der Quellcode steht unter der [MIT-Lizenz](LICENSE). Ollama und Modelle sind nicht enthalten und behalten ihre eigenen Lizenzen.

## English quickstart for contributors

SaldoLens is a local, German-language, Windows-first personal finance dashboard. The application UI stays in German; contributor docs, issues, and pull requests are in English.

- **Requirements:** [Python 3.14](https://www.python.org/downloads/windows/) on Windows and a modern browser. No third-party Python packages are required, and [local Ollama](#optional-lokale-ki-mit-ollama) is optional.
- **Supported input:** Only the two tested DKB current-account (*Girokonto*) EUR CSV formats are supported — see the [German import guide](#dkb-import-formate-und-grenzen) for details.
- **Run locally** in a fresh, disposable checkout folder (PowerShell):

  ```powershell
  py -3.14 app.py --init  # once only: create an empty local ledger
  py -3.14 app.py         # normal startup (use --port 8766 if 8765 is busy)
  ```

  Then open the URL printed by that process in your browser (default: **[http://localhost:8765](http://localhost:8765)**). To try an import safely, use the fully synthetic fixture [`docs/examples/dkb-girokonto-demo.csv`](docs/examples/dkb-girokonto-demo.csv) in that separate test copy.
- **Safety rules:** Never run contributor work against real banking data or commit/attach personal CSVs, SQLite databases, or backups, and do **not** run `--init` against an existing ledger.
- **Full German user guide:** [Schnellstart](#schnellstart-unter-windows) · [DKB-Import](#dkb-import-formate-und-grenzen) · [Ollama](#optional-lokale-ki-mit-ollama) · [Datenschutz & Sicherheit](#datenschutz-und-sicherheit) · [Contributing guide](CONTRIBUTING.md)
