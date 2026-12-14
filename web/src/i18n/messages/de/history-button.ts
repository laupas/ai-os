import type { Translation } from "@/i18n/i18n";
import type { historyButtonMessages } from "@/i18n/messages/history-button";

export default {
  title: "Verlauf von {label}",
  description: "Jedes Speichern ist ein Commit; Wiederherstellen macht einen neuen.",
  noHistory: "Noch kein Verlauf.",
  restoreTitle: "Diese Version wiederherstellen?",
  restoreBody: "Sie wird zur aktuellen Version, Stand {when}. Nichts geht verloren: Die ersetzte Version bleibt im Verlauf.",
  restored: "Wiederhergestellt. Gilt ab dem nächsten Durchgang.",
  restoreVersion: "Diese Version wiederherstellen",
  noChange: "Keine Änderung in dieser Datei.",
} satisfies Translation<typeof historyButtonMessages>;
