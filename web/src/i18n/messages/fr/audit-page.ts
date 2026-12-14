import type { Translation } from "@/i18n/i18n";
import type { auditPageMessages } from "@/i18n/messages/audit-page";

export default {
  title: "Audit",
  description: "Qui a changé quoi, et quand. La configuration du dépôt git est lue dans son historique, y compris les commits faits sur l'hôte.",
  reload: "Recharger",
  noun: "entrées",
  areas: "domaines",
  actions: "actions",
  people: "personnes",
  empty: "Rien d'enregistré pour l'instant.",
  created: "créé",
  changed: "modifié",
  deleted: "supprimé",
  performed: "effectué",
} satisfies Translation<typeof auditPageMessages>;
