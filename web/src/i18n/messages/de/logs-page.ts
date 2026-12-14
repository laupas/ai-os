import type { Translation } from "@/i18n/i18n";
import type { logsPageMessages } from "@/i18n/messages/logs-page";

export default {
  title: "Logs",
  lastHours: "letzte {hours} h",
  follow: "mitlesen",
  reload: "Neu laden",
  nothing: "Nichts auf dieser Stufe.",
} satisfies Translation<typeof logsPageMessages>;
