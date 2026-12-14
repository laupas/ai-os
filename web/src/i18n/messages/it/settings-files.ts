import type { Translation } from "@/i18n/i18n";
import type { settingsFilesMessages } from "@/i18n/messages/settings-files";

export default {
  savedCommitted: "Salvato e committato. Riavvia ai-os per applicarlo.",
  title: "File",
  description: "Le cartelle che gli strumenti per i file degli agenti (Read, Grep, Glob, Edit, Write) possono raggiungere; nient'altro. Una cartella che raggiungerebbe i dati di ai-os, il suo codice o il sistema viene rifiutata. In Docker una cartella deve essere montata nel container per esserci. Si applica subito.",
  readWrite: "Lettura e scrittura",
  readWriteHint: "Gli agenti possono leggere e modificare i file qui.",
  readOnly: "Sola lettura",
  readOnlyHint: "Gli agenti possono leggere i file qui, non modificarli.",
  mounted: "Montato nel container",
  read: "lettura",
  write: "scrittura",
  noMounts: "Nessun'altra cartella è montata nel container; aggiungine una sotto volumes in docker-compose.yml per condividerla.",
  neverReachable: "Mai raggiungibili: {paths}.",
  none: "nessuna",
  notThere: "non presente",
  removePath: "Rimuovi {path}",
} satisfies Translation<typeof settingsFilesMessages>;
