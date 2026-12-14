import type { Translation } from "@/i18n/i18n";
import type { aiNoticeMessages } from "@/i18n/messages/ai-notice";

export default {
  notice: "Le risposte sono generate dall'IA e possono essere sbagliate.",
} satisfies Translation<typeof aiNoticeMessages>;
