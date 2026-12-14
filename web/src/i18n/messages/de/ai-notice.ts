import type { Translation } from "@/i18n/i18n";
import type { aiNoticeMessages } from "@/i18n/messages/ai-notice";

export default {
  notice: "Antworten werden von einer KI erzeugt und können falsch sein.",
} satisfies Translation<typeof aiNoticeMessages>;
