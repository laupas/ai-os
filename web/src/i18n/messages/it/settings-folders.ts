import type { Translation } from "@/i18n/i18n";
import type { settingsFoldersMessages } from "@/i18n/messages/settings-folders";

export default {
  title: "Cartelle",
  description: "Le tre cartelle in cui ai-os tiene i suoi dati, quanto sono grandi e quanto spazio resta sui loro dischi. Apri una cartella per vedere cosa occupa lo spazio. Solo nomi e dimensioni: qui nessun file viene aperto o modificato.",
  refresh: "Aggiorna",
  rootData: "Dati",
  rootDataHint: "utenti, conversazioni, memorie, accessi, log, indici",
  rootConfig: "Configurazione",
  rootConfigHint: "il repository di configurazione con la sua cronologia",
  rootStorages: "Spazi di archiviazione",
  rootStoragesHint: "i file degli spazi di archiviazione e le loro versioni",
  insideData: "dentro Dati",
  diskFree: "{free} liberi su {total} sul suo disco",
  where: "Posizione",
  empty: "Questa cartella è vuota.",
  link: "link",
  files: {
    one: "{count} file",
    other: "{count} file",
  },
} satisfies Translation<typeof settingsFoldersMessages>;
