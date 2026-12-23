import type { Translation } from "@/i18n/i18n";
import type { aiosToolGroupsMessages } from "@/i18n/messages/aios-tool-groups";

export default {
  searchLabel: "Unterhaltungen durchsuchen",
  searchHint: "Frühere Unterhaltungen des aktuellen Benutzers durchsuchen.",
  askLabel: "Den Benutzer fragen",
  askHint: "Dem Benutzer eine Frage mit Auswahlmöglichkeiten stellen und auf die Antwort warten.",
  sendLabel: "Nachrichten senden",
  sendHint: "Personen auf einem Kanal schreiben oder einen Webhook aufrufen. Kann vorher eine Freigabe verlangen.",
  goalsLabel: "Ziele",
  goalsHint: "Ziele über mehrere Unterhaltungen verfolgen und Fortschritte festhalten. Anlegen oder Beenden bestätigt die Person selbst.",
  artifactsLabel: "Artefakte erstellen",
  artifactsHint: "Eine Datei, Seite oder Excel-Arbeitsmappe erstellen, die der Benutzer öffnen kann.",
  codeLabel: "Python ausführen",
  codeHint: "Ein Python-Skript in einer Sandbox auf Connector-Daten ausführen, für genaue Summen und formatierte Excel-Dateien. Kein Netzwerk, kein Zugriff auf ai-os.",
  imagesLabel: "Bilder erstellen",
  imagesHint: "Bilder mit dem Bilddienst aus Einstellungen → Bilder zeichnen oder ein Bild aus dem Chat ändern. Jedes Bild kostet Geld.",
  logsLabel: "Logs lesen",
  logsHint: "Das eigene Log von ai-os lesen.",
  waitLabel: "Warten",
  waitHint: "Bis zu 10 Minuten pausieren und dann weitermachen, z. B. um einen Job erneut zu prüfen.",
  configLabel: "Konfiguration ändern",
  configHint: "Agenten, Skills, Trigger und Ähnliches auflisten und lesen; eine Änderung fragt immer einen Administrator.",
  otherLabel: "Andere",
  someOf: "({on} von {total})",
} satisfies Translation<typeof aiosToolGroupsMessages>;
