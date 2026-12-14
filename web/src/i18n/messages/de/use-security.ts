import type { Translation } from "@/i18n/i18n";
import type { useSecurityMessages } from "@/i18n/messages/use-security";

export default {
  dataDir: "Der Secrets-Schlüssel liegt im Datenverzeichnis, wo ihn jede Kopie der Daten mitträgt. Verschiebe ihn nach AIOS_SECRETS_KEY.",
  unreadable: {
    one: "{count} gespeichertes Secret lässt sich mit dem verwendeten Schlüssel nicht öffnen.",
    other: "{count} gespeicherte Secrets lassen sich mit dem verwendeten Schlüssel nicht öffnen.",
  },
  rotated: "Jedes Secret ist auf dem neuen Schlüssel: entferne AIOS_SECRETS_KEY_PREVIOUS und starte neu.",
} satisfies Translation<typeof useSecurityMessages>;
