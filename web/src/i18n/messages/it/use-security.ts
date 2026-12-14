import type { Translation } from "@/i18n/i18n";
import type { useSecurityMessages } from "@/i18n/messages/use-security";

export default {
  dataDir: "La chiave dei segreti è nella cartella dei dati, dove ogni copia dei dati la porta con sé. Spostala in AIOS_SECRETS_KEY.",
  unreadable: {
    one: "{count} segreto salvato non si può aprire con la chiave in uso.",
    other: "{count} segreti salvati non si possono aprire con la chiave in uso.",
  },
  rotated: "Ogni segreto è sulla nuova chiave: rimuovi AIOS_SECRETS_KEY_PREVIOUS e riavvia.",
} satisfies Translation<typeof useSecurityMessages>;
