# TechniSat Aufnahmen kopieren (inoffiziell)

[English version](README.md)

Kleines Windows-Programm, um Aufnahmen von einem **TechniSat DIGIT ISIO STC+** (und vermutlich ähnlichen TechniSat-Receivern mit USB-Festplatte) über das Netzwerk auf den PC zu kopieren und Aufnahmen auf dem Receiver zu löschen. Es ist eine unabhängige Alternative zu *Mediaport*, das auf neueren Windows-Versionen zumindest bei mir häufig abstürzt. Die Oberfläche gibt es auf **Deutsch und Englisch** (Umschalten per Knopf oben rechts).

> **Hinweis:** Dies ist kein Produkt von TechniSat und steht in keiner Verbindung zur TechniSat Digital GmbH. Das Netzwerkprotokoll wurde aus einem Mitschnitt des Datenverkehrs zwischen Mediaport und dem eigenen Receiver nachgebaut. Es gibt keine offizielle Dokumentation. Benutzung auf eigene Gefahr.

---

## 1. Voraussetzungen

| Was | Details |
|---|---|
| Betriebssystem | Windows 10 oder 11 (die Oberfläche ist dafür gestaltet). Kopierfunktion und Kommandozeile laufen dank Python möglicherweise auch unter Linux oder macOS; das ist **nicht getestet**. |
| Python | Version 3.9 oder neuer. Entwickelt und getestet wurde das Programm mit Python 3.12. Bei der Installation „Add python.exe to PATH“ anhaken. Die Standardinstallation enthält `tkinter` (Oberfläche); weitere Pakete werden nicht benötigt. |
| Netzwerk | PC und Receiver im selben Heimnetz (LAN oder WLAN). Die IP-Adresse des Receivers steht in dessen Netzwerkeinstellungen. |
| Receiver | TechniSat DIGIT ISIO STC+ mit angeschlossener USB-Festplatte, auf der ein Ordner `recordings` liegt. Andere Modelle oder andere externe Festplatten sind **nicht getestet**. |
| Firewall | Ausgehende TCP-Verbindungen zu Port **2376** des Receivers müssen erlaubt sein (Windows erlaubt das normalerweise). |
| Mediaport | Sollte **nicht gleichzeitig laufen** (im Task-Manager prüfen, dass kein Mediaport-Prozess mehr offen ist). |
| Speicherplatz | Aufnahmen sind groß (grob 1 bis 5 GB pro Stunde). Das Programm warnt, wenn der freie Platz knapp wird. |

## 2. Installation und Start

1. `Receiver-Media-Manager.pyw` in einen beliebigen Ordner legen, z. B. `C:\Tools\Receiver-Media-Manager\`.
2. Doppelklick auf die Datei (ohne Konsolenfenster), oder in der Eingabeaufforderung:
   ```
   cd C:\Tools\Receiver-Media-Manager
   python Receiver-Media-Manager.pyw
   ```
3. Beim ersten Start oben die **IP-Adresse des Receivers** eintragen. IP-Adresse und Zielordner werden danach automatisch gemerkt (in `%USERPROFILE%\.Receiver-Media-Manager.json`).

Die Endung `.pyw` sorgt dafür, dass beim Doppelklick kein schwarzes Konsolenfenster aufgeht. Wer lieber eine normale `.py`-Datei möchte, benennt sie einfach um; die Funktion bleibt gleich. Bei Problemen beim Start (z. B. fehlendes `tkinter`) erscheint ohne Konsole keine Meldung. Dann einmal über die Eingabeaufforderung mit `python Receiver-Media-Manager.pyw` starten.

Der vorgegebene Zielordner ist `Videos\Receiver-Media-Manager Recordings` im Benutzerordner. Er lässt sich im Programm („Ändern…“) oder im Skript (`DEFAULT_TARGET`) ändern. `DEFAULT_IP` ist standardmäßig leer und kann bei Bedarf im Skript eingetragen werden.

## 3. Bedienung

**Sprache und Aussehen:** Der Knopf oben rechts („English“ / „Deutsch“) schaltet die Sprache um, „Hell / Dunkel“ das Farbschema. Beides wird gemerkt. Standardmäßig richtet sich die Sprache nach der Anzeigesprache von Windows.

**Verbinden:** Ist beim Start schon eine IP-Adresse gespeichert, verbindet sich das Programm automatisch. Ein Fortschrittsbalken und ein Countdown zeigen, wie lange der Verbindungsversuch noch läuft. Sonst die IP eintragen und auf *Verbinden* klicken. Nach dem Verbinden zeigt der Knopf „Verbunden“, oben erscheinen der Name des Receivers und der Name der Festplatte, und die Liste zeigt alle Aufnahmen.

**Liste:** Ein Klick auf eine Spaltenüberschrift sortiert (der Pfeil zeigt die Richtung). Das Feld *Suchen* filtert die Aufnahmen nach dem Titel. Mit Strg+A werden alle sichtbaren Aufnahmen markiert, mit Strg+Klick oder Umschalt+Klick mehrere einzeln.

| Spalte | Bedeutung |
|---|---|
| Titel | Name der Aufnahme (erste Sendung) |
| Aufgenommen | Beginn der Aufnahme |
| Größe | Größe von Film und Markierungsdatei auf dem Receiver |
| ID | interne Nummer des Receivers; wird nach dem Löschen wiederverwendet |

**Kopieren** (blau, rechts unten): Aufnahmen markieren, Zielordner prüfen, *Kopieren* klicken. Fortschritt und Geschwindigkeit stehen unten. *Abbrechen* beendet den Vorgang (angefangene Dateien werden entfernt). Ist *Bereits kopierte überspringen* aktiv, werden Aufnahmen übersprungen, die schon vollständig im Zielordner liegen.

**Löschen** (rot umrandet, links unten): Aufnahmen markieren, *Löschen* klicken. Es erscheint eine Abfrage mit Titel, Zeit und Größe (vorausgewählt ist „Nein“). Wurde für eine Aufnahme keine vollständige Kopie im Zielordner gefunden, gibt es einen deutlichen Warnhinweis und eine zweite Rückfrage. **Gelöschte Aufnahmen sind endgültig weg.** Das Programm liest die Liste direkt vor dem Löschen neu und sucht die Aufnahme über Titel, Zeit und Größe, nicht nur über die ID.

**Verbindung:** Wird die Verbindung getrennt, baut das Programm sie beim nächsten Kopieren oder Löschen automatisch neu auf. Die Auswahl bleibt erhalten.

## 4. Was wird im Zielordner angelegt?

Pro Aufnahme ein Ordner mit Titel und Aufnahmezeit, z. B.:

```
D:\Recordings\
└── Beispielfilm 01.01.2026 20_15_00\
    ├── Beispielfilm.ts      der Film (MPEG-Transportstrom)
    ├── Beispielfilm.DESC    Sendungsinformationen des Receivers (Rohdaten)
    └── Beispielfilm.MKS     Markierungen des Receivers (Rohdaten)
```

Zeichen, die Windows in Namen nicht erlaubt (z. B. `:`), werden durch `_` ersetzt. Die Ordnernamen sind unabhängig von der Sprache der Oberfläche.

## 5. Einstellungen im Skript

Am Anfang von `Receiver-Media-Manager.pyw`:

| Einstellung | Bedeutung |
|---|---|
| `DEFAULT_IP`, `DEFAULT_TARGET` | Vorgaben für IP-Adresse (leer) und Zielordner (`Videos\Receiver-Media-Manager Recordings`) |
| `FOLDER_NAME`, `FILE_NAME`, `EXTENSIONS` | Aufbau der Ordner- und Dateinamen |
| `THEME` | `"auto"`, `"hell"` oder `"dunkel"` |
| `LANGUAGE` | `"auto"`, `"de"` oder `"en"` |

## 6. Kommandozeile

```
python Receiver-Media-Manager.pyw --list --ip 192.168.1.50                  Aufnahmen auflisten
python Receiver-Media-Manager.pyw --copy 40 --target D:\Recordings          Aufnahme mit der ID 40 kopieren
python Receiver-Media-Manager.pyw --delete 40                               Aufnahme löschen (mit Rückfrage)
python Receiver-Media-Manager.pyw --lang en ...                             Sprache der Meldungen wählen
```

Die älteren deutschen Schalter `--liste`, `--kopiere`, `--loesche` und `--ziel` funktionieren weiterhin.

## 7. Wenn etwas nicht klappt

Das Programm schreibt ein Protokoll in `Receiver-Media-Manager.log` (der Name folgt dem Skriptnamen, die Datei liegt neben dem Skript; ist dieser Ordner nicht beschreibbar, im Benutzerordner `%USERPROFILE%`; den genauen Pfad nennen auch die Fehlermeldungen des Programms). Die Datei bleibt klein: Ab etwa 0,5 MB wird sie rotiert, es bleiben höchstens zwei ältere Kopien (`.log.1`, `.log.2`). Bei Problemen bitte zuerst diese Datei ansehen. Sie enthält technische Daten (z. B. IP-Adresse und Titel von Aufnahmen), daher vor dem Weitergeben prüfen.

| Meldung / Problem | Mögliche Ursache und Abhilfe |
|---|---|
| Liste lädt nicht, Kopieren oder Löschen schlägt fehl | Nimmt der Receiver gerade auf, kann der Zugriff verzögert oder blockiert sein. Aufnahme beenden bzw. abwarten und erneut verbinden. |
| „Zeitüberschreitung beim Warten auf den Recorder“ | Mediaport läuft noch (Task-Manager prüfen) oder der Receiver ist anderweitig verbunden. Alle anderen Programme schließen und erneut verbinden. Auch die IP-Adresse prüfen. |
| „Der Recorder hat die Verbindung geschlossen“ | Erneut verbinden. Hilft das nicht, den Receiver kurz aus- und wieder einschalten. |
| Liste leer oder „Kein Ordner recordings“ | Die Festplatte enthält keinen Ordner `recordings`. |
| Festplatte gewechselt | Auf *Verbinden* klicken, damit die Laufwerke neu gelesen werden. Es wird das erste Laufwerk mit einem Ordner `recordings` verwendet. |
| Film springt am Anfang | Bei kurzen Ausschnitten normal, weil mitten im Bildablauf geschnitten wurde. |

## 8. Bekannte Einschränkungen

- Nur ein Laufwerk wird angezeigt (das erste mit einem Ordner `recordings`).
- Eine abgebrochene Kopie kann nicht fortgesetzt werden.
- Das Protokoll wurde nur beobachtet, nicht dokumentiert. Eine neue Firmware des Receivers kann das Verhalten ändern.
- Kopiergeschützte (verschlüsselte) Sendungen werden **nicht** entschlüsselt. Das Programm kopiert die Daten genau so, wie sie der Receiver liefert.
- Die `DESC`-Datei enthält zusätzliche Informationen zur Aufnahme. Sie wird unverändert als Rohdatei kopiert und weder entschlüsselt noch ausgewertet.

## 9. Unterstützung

Wenn Ihnen dieses Tool nützt, können Sie die [Weiterentwicklung unterstützen](https://buymeacoffee.com/blade_1981). Das ist freiwillig und begründet keinen Anspruch auf Leistungen oder Support.

## 10. Lizenz und Rechtliches

### Lizenz

Dieses Projekt steht unter der **[PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0)**. Den verbindlichen englischen Lizenztext enthält die Datei [`LICENSE`](LICENSE). Die folgende Zusammenfassung ist unverbindlich:

- Private und nicht kommerzielle Nutzung, auch zum Anpassen für den eigenen Gebrauch, ist erlaubt.
- Weitergeben oder verändert weitergeben ist unter nicht kommerziellen Bedingungen erlaubt, sofern der Lizenztext (oder sein Link) und die Zeile `Required Notice:` aus der Datei `LICENSE` mitgegeben werden.
- Jede kommerzielle Nutzung ist nur mit meiner vorherigen schriftlichen Zustimmung erlaubt. Anfragen bitte über mein GitHub-Profil.

Hinweis: Die Lizenz ist keine anerkannte Open-Source-Lizenz im Sinne der Open Source Initiative. Der Quellcode ist öffentlich einsehbar, das Projekt ist aber nicht „Open Source“ im engeren Sinn.

### Haftungsausschluss

Die Verwendung des Programms erfolgt auf eigene Verantwortung. Es wird keine Gewähr für Fehlerfreiheit oder störungsfreien Betrieb übernommen (siehe auch Abschnitt „No Liability“ der Lizenz).

Das Programm kann Aufnahmen auf dem Receiver unwiderruflich löschen. Vor dem Löschen immer prüfen, ob die Kopie vollständig und abspielbar ist. Für Datenverluste oder Schäden durch die Verwendung des Programms wird keine Haftung übernommen.

Dieses Handbuch ist keine Rechtsberatung.

### Marken und Urheberrecht

- Das Programm ist für den **privaten Gebrauch** mit dem eigenen Receiver und eigenen Aufnahmen gedacht.
- Ob und wie weit Aufnahmen kopiert, weitergegeben oder veröffentlicht werden dürfen, richtet sich nach dem Urheberrecht, nicht nach diesem Programm.
- „TechniSat“, „DIGIT ISIO“ und „Mediaport“ sind Namen bzw. Marken der jeweiligen Rechteinhaber und werden hier nur zur Beschreibung der Kompatibilität genannt.
- Nach meinem Kenntnisstand enthält das Programm keinen übernommenen Quellcode aus der Software Mediaport.
- Dieses Projekt steht in keiner offiziellen Verbindung zu TechniSat oder anderen genannten Markeninhabern.

### Entwicklung und Codeherkunft

Dieses Programm wurde unter maßgeblicher Unterstützung von KI-Werkzeugen entwickelt. Ich habe die Entwicklung begleitet, die Anforderungen festgelegt und den erzeugten Quellcode angepasst und überprüft.
Es wurde nach bestem Wissen und Gewissen darauf geachtet, keine fremden urheberrechtlich geschützten Quellcodebestandteile wissentlich und unberechtigt zu übernehmen.
Da die Entwicklung teilweise mithilfe von KI erfolgte, kann die Herkunft sämtlicher einzelner Codebestandteile nicht zweifelsfrei nachvollzogen und eine vollständige Freiheit von Rechten Dritter nicht garantiert werden.
Sollten Rechteinhaber der Ansicht sein, dass Teile dieses Projekts ihre Urheber- oder sonstigen Rechte verletzen, bitte ich um eine Mitteilung mit Angabe der betroffenen Inhalte und der geltend gemachten Rechte (z. B. über mein GitHub-Profil).
Ich werde solche Hinweise zeitnah prüfen und gegebenenfalls betroffene Inhalte entfernen, ersetzen oder die Veröffentlichung bis zur Klärung vorübergehend aussetzen.
Vielen Dank für einen respektvollen Umgang mit den Rechten Dritter.

---

Required Notice: Copyright (c) 2026 Blade-1981 (https://github.com/Blade-1981)
