import type { Translation } from "@/i18n/i18n";
import type { logsPageMessages } from "@/i18n/messages/logs-page";

export default {
  title: "Logi",
  lastHours: "ostatnie {hours} h",
  follow: "śledź",
  reload: "Odśwież",
  nothing: "Nic na tym poziomie.",
} satisfies Translation<typeof logsPageMessages>;
