import type { Translation } from "@/i18n/i18n";
import type { historyButtonMessages } from "@/i18n/messages/history-button";

export default {
  title: "Historia: {label}",
  description: "Każdy zapis to commit; przywrócenie tworzy nowy.",
  noHistory: "Brak historii.",
  restoreTitle: "Przywrócić tę wersję?",
  restoreBody: "Stanie się bieżącą wersją, według stanu z {when}. Nic nie przepada: zastąpiona wersja zostaje w historii.",
  restored: "Przywrócono. Obowiązuje od następnej tury.",
  restoreVersion: "Przywróć tę wersję",
  noChange: "Brak zmian w tym pliku.",
} satisfies Translation<typeof historyButtonMessages>;
