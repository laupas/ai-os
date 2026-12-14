import type { Translation } from "@/i18n/i18n";
import type { auditPageMessages } from "@/i18n/messages/audit-page";

export default {
  title: "Audit",
  description: "Wer was wann geändert hat. Die Konfiguration im Git-Repository wird aus seinem Verlauf gelesen, auch Commits, die auf dem Host gemacht wurden.",
  reload: "Neu laden",
  noun: "Einträge",
  areas: "Bereiche",
  actions: "Aktionen",
  people: "Personen",
  empty: "Noch nichts aufgezeichnet.",
  created: "erstellt",
  changed: "geändert",
  deleted: "gelöscht",
  performed: "ausgeführt",
} satisfies Translation<typeof auditPageMessages>;
