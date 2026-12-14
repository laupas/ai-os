import type { Translation } from "@/i18n/i18n";
import type { auditPageMessages } from "@/i18n/messages/audit-page";

export default {
  title: "Audit",
  description: "Chi ha cambiato cosa, e quando. La configurazione nel repository git viene letta dalla sua cronologia, compresi i commit fatti sull'host.",
  reload: "Ricarica",
  noun: "voci",
  areas: "aree",
  actions: "azioni",
  people: "persone",
  empty: "Ancora niente di registrato.",
  created: "creato",
  changed: "modificato",
  deleted: "eliminato",
  performed: "eseguito",
} satisfies Translation<typeof auditPageMessages>;
