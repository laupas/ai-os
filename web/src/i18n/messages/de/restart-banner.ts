import type { Translation } from "@/i18n/i18n";
import type { restartBannerMessages } from "@/i18n/messages/restart-banner";

export default {
  confirmTitle: "ai-os neu starten?",
  confirmBody: "Laufende Durchgänge werden gestoppt. Die Seite lädt neu, sobald ai-os wieder da ist.",
  confirmAction: "Neu starten",
  changed: "{file} hat sich seit dem Start von ai-os in einem Teil geändert, der erst nach einem Neustart gilt: Kanäle, Web, Eigentümer oder Sammlungszugriff.",
  restartNow: "Jetzt neu starten",
} satisfies Translation<typeof restartBannerMessages>;
