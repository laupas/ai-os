import type { Translation } from "@/i18n/i18n";
import type { settingsFilesMessages } from "@/i18n/messages/settings-files";

export default {
  savedCommitted: "Enregistré et commité. Redémarrez ai-os pour l'appliquer.",
  title: "Fichiers",
  description: "Les dossiers que les outils de fichiers des agents (Read, Grep, Glob, Edit, Write) peuvent atteindre ; rien d'autre. Un dossier qui atteindrait les données d'ai-os, son code ou le système est refusé. Dans Docker, un dossier doit être monté dans le conteneur pour y être. S'applique aussitôt.",
  readWrite: "Lecture et écriture",
  readWriteHint: "Les agents peuvent lire et modifier les fichiers ici.",
  readOnly: "Lecture seule",
  readOnlyHint: "Les agents peuvent lire les fichiers ici, pas les modifier.",
  mounted: "Monté dans le conteneur",
  read: "lecture",
  write: "écriture",
  noMounts: "Aucun autre dossier n'est monté dans le conteneur ; ajoutez-en un sous volumes dans docker-compose.yml pour le partager.",
  neverReachable: "Jamais accessible : {paths}.",
  none: "aucun",
  notThere: "absent",
  removePath: "Retirer {path}",
} satisfies Translation<typeof settingsFilesMessages>;
