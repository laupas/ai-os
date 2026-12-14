import type { Translation } from "@/i18n/i18n";
import type { memoryHelpMessages } from "@/i18n/messages/memory-help";

export default {
  preference: "{kind}: eine feste Tatsache über den Eigentümer, die jede Antwort prägen soll. Für Wohnort, Zeitzone, Sprachen, Arbeitszeiten, Tonfall, Grussformel in Mails. Betreff: der Bereich (\"Zeitzone\"), Text: die Tatsache (\"Europe/Zurich\"). Kommt vollständig in jeden Durchgang, also halte sie bei einer Zeile.",
  person: "{kind}: was ai-os über jemanden wissen soll. Für Beziehungen, Geburtstage, wie die Person erreicht werden möchte. Betreff: ihr Name (\"Anna\"), Text: die Fakten (\"Meine Schwester, Geburtstag 3. Mai, mag lieber Signal.\"). Telefonnummer oder Mailadresse gehören zum Benutzer unter Einstellungen → Benutzer, nicht hierher.",
  topic: "{kind}: alles andere, woran sich ai-os beim Namen erinnern soll. Für ein Haus, ein Auto, einen Plan, eine Regel für einen Agenten oder ein Ergebnis, das ein Trigger dem nächsten hinterlässt. Betreff: der Name (\"Chalet Matten\"), Text: was zählt (\"Heizung über Homey; normal 19 °C; Hauswart Hans.\").",
  named: "Personen und Themen: jeder Durchgang sieht die Liste der Betreffe; der volle Text kommt dazu, wenn die Nachricht den Betreff als ganzes Wort nennt (\"Ist das Chalet Matten warm?\").",
  note: "{kind}: alles Übrige, etwa ein Tagebucheintrag oder eine Idee. Nie im Prompt; nur gefunden, wenn du danach fragst (\"was habe ich mir zu … notiert\").",
  page1: "Was ai-os wissen soll, ohne dass man es ihm nochmals sagt. Der Erinnerungs-Agent speichert eine, wenn du \"merk dir …\" sagst; du kannst sie auch hier hinzufügen und bearbeiten.",
  page2: "Ein Eintrag pro Betreff: füge neue Fakten dort hinzu statt einen zweiten Eintrag anzulegen. Duplikate und ähnliche Einträge sind markiert; führe sie zusammen. Prompt zeigt genau, was die Durchgänge einer Person bekommen.",
  page3: "Nur der Agent, der einen Durchgang als Erster beantwortet (der Orchestrator oder der, den ein Trigger oder eine Einbettung nennt), liest Erinnerungen in seinem Prompt; er gibt weiter, was ein Hilfsagent braucht.",
  owner1: "Wem die Erinnerung gehört. Deine eigenen erreichen nur deine Durchgänge, die eines Teams die jedes Mitglieds, geteilte die von allen (Fakten zum Haushalt, Firmenregeln).",
  owner2: "Geteilte Erinnerungen brauchen die Berechtigung, geteilte Erinnerungen zu verwalten, und speichert ein Agent eine geteilte oder Team-Erinnerung, wartet das auf eine Freigabe.",
  subject1: "Ein kurzer Name dafür, worum es geht, z. B. \"Wohnungen\", \"Anna\" oder \"Chalet Matten\". Einträge mit gleicher Art und gleichem Betreff werden gruppiert und sollten zu einem zusammengeführt werden.",
  subject2: "Bei Personen und Themen ist der Betreff das Wort, das eine Nachricht enthalten muss, damit der volle Text in den Prompt kommt; nimm also den Namen, den du tatsächlich sagst.",
} satisfies Translation<typeof memoryHelpMessages>;
