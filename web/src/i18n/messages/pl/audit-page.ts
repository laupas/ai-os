import type { Translation } from "@/i18n/i18n";
import type { auditPageMessages } from "@/i18n/messages/audit-page";

export default {
  title: "Audyt",
  description: "Kto co zmienił i kiedy. Konfiguracja w repozytorium git jest czytana z jego historii, łącznie z commitami zrobionymi na hoście.",
  reload: "Odśwież",
  noun: "wpisów",
  areas: "obszary",
  actions: "działania",
  people: "osoby",
  empty: "Nic jeszcze nie zapisano.",
  created: "utworzono",
  changed: "zmieniono",
  deleted: "usunięto",
  performed: "wykonano",
} satisfies Translation<typeof auditPageMessages>;
