import type { Translation } from "@/i18n/i18n";
import type { historyButtonMessages } from "@/i18n/messages/history-button";

export default {
  title: "Historique de {label}",
  description: "Chaque enregistrement est un commit ; une restauration en crée un nouveau.",
  noHistory: "Pas encore d'historique.",
  restoreTitle: "Restaurer cette version ?",
  restoreBody: "Elle devient la version actuelle, telle qu'au {when}. Rien n'est perdu : la version qu'elle remplace reste dans l'historique.",
  restored: "Restauré. S'applique au prochain tour.",
  restoreVersion: "Restaurer cette version",
  noChange: "Aucune modification dans ce fichier.",
} satisfies Translation<typeof historyButtonMessages>;
