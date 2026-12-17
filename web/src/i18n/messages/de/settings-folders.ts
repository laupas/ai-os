import type { Translation } from "@/i18n/i18n";
import type { settingsFoldersMessages } from "@/i18n/messages/settings-folders";

export default {
  title: "Ordner",
  description: "Die drei Ordner, in denen ai-os seine Daten hält, wie gross sie sind und wie viel Platz ihre Datenträger noch haben. Einen Ordner öffnen zeigt, was den Platz braucht. Nur Namen und Grössen: hier wird keine Datei geöffnet oder geändert.",
  refresh: "Aktualisieren",
  rootData: "Daten",
  rootDataHint: "Benutzer, Unterhaltungen, Erinnerungen, Anmeldungen, Logs, Indizes",
  rootConfig: "Konfiguration",
  rootConfigHint: "das Konfigurations-Repository mit seinem Verlauf",
  rootStorages: "Ablagen",
  rootStoragesHint: "die Dateien der Ablagen und ihre Versionen",
  insideData: "in Daten",
  diskFree: "{free} frei von {total} auf seinem Datenträger",
  where: "Ort",
  empty: "Dieser Ordner ist leer.",
  link: "Link",
  files: {
    one: "{count} Datei",
    other: "{count} Dateien",
  },
} satisfies Translation<typeof settingsFoldersMessages>;
