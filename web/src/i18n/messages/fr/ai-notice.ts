import type { Translation } from "@/i18n/i18n";
import type { aiNoticeMessages } from "@/i18n/messages/ai-notice";

export default {
  notice: "Les réponses sont générées par une IA et peuvent être erronées.",
} satisfies Translation<typeof aiNoticeMessages>;
