import type { Translation } from "@/i18n/i18n";
import type { logsPageMessages } from "@/i18n/messages/logs-page";

export default {
  title: "Log",
  lastHours: "ultime {hours} h",
  follow: "segui",
  reload: "Ricarica",
  nothing: "Niente a questo livello.",
} satisfies Translation<typeof logsPageMessages>;
