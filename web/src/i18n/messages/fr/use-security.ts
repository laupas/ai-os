import type { Translation } from "@/i18n/i18n";
import type { useSecurityMessages } from "@/i18n/messages/use-security";

export default {
  dataDir: "La clé des secrets est dans le dossier de données, où chaque copie des données l'emporte avec elle. Déplacez-la dans AIOS_SECRETS_KEY.",
  unreadable: {
    one: "{count} secret enregistré ne peut pas être ouvert avec la clé utilisée.",
    other: "{count} secrets enregistrés ne peuvent pas être ouverts avec la clé utilisée.",
  },
  rotated: "Chaque secret utilise la nouvelle clé : supprimez AIOS_SECRETS_KEY_PREVIOUS et redémarrez.",
} satisfies Translation<typeof useSecurityMessages>;
