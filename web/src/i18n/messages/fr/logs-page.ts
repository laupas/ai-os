import type { Translation } from "@/i18n/i18n";
import type { logsPageMessages } from "@/i18n/messages/logs-page";

export default {
  title: "Journaux",
  lastHours: "dernières {hours} h",
  follow: "suivre",
  reload: "Recharger",
  nothing: "Rien à ce niveau.",
} satisfies Translation<typeof logsPageMessages>;
