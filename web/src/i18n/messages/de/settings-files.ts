import type { Translation } from "@/i18n/i18n";
import type { settingsFilesMessages } from "@/i18n/messages/settings-files";

export default {
  savedCommitted: "Gespeichert und committet. Starte ai-os neu, damit es gilt.",
  title: "Dateien",
  description: "Die Ordner, die die Datei-Tools der Agenten (Read, Grep, Glob, Edit, Write) erreichen dürfen; sonst nichts. Ein Ordner, der die eigenen Daten von ai-os, seinen Code oder das System erreichen würde, wird abgelehnt. In Docker muss ein Ordner in den Container eingebunden sein, damit er dort ist. Gilt sofort.",
  readWrite: "Lesen und schreiben",
  readWriteHint: "Agenten dürfen hier Dateien lesen und ändern.",
  readOnly: "Nur lesen",
  readOnlyHint: "Agenten dürfen hier Dateien lesen, aber nicht ändern.",
  mounted: "In den Container eingebunden",
  read: "lesen",
  write: "schreiben",
  noMounts: "Kein weiterer Ordner ist in den Container eingebunden; füge einen unter volumes in docker-compose.yml hinzu, um ihn freizugeben.",
  neverReachable: "Nie erreichbar: {paths}.",
  none: "keine",
  notThere: "nicht vorhanden",
  removePath: "{path} entfernen",
} satisfies Translation<typeof settingsFilesMessages>;
