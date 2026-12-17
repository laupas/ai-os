import type { Translation } from "@/i18n/i18n";
import type { settingsFoldersMessages } from "@/i18n/messages/settings-folders";

export default {
  title: "Dossiers",
  description: "Les trois dossiers où ai-os garde ses données, leur taille et la place qui reste sur leurs disques. Ouvrez un dossier pour voir ce qui prend la place. Noms et tailles seulement : rien ici n'ouvre ni ne modifie un fichier.",
  refresh: "Actualiser",
  rootData: "Données",
  rootDataHint: "utilisateurs, conversations, mémoires, connexions, journaux, index",
  rootConfig: "Configuration",
  rootConfigHint: "le dépôt de configuration avec son historique",
  rootStorages: "Espaces de stockage",
  rootStoragesHint: "les fichiers des espaces de stockage et leurs versions",
  insideData: "dans Données",
  diskFree: "{free} libres sur {total} sur son disque",
  where: "Emplacement",
  empty: "Ce dossier est vide.",
  link: "lien",
  files: {
    one: "{count} fichier",
    other: "{count} fichiers",
  },
} satisfies Translation<typeof settingsFoldersMessages>;
