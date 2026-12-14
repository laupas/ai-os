import type { Translation } from "@/i18n/i18n";
import type { aiNoticeMessages } from "@/i18n/messages/ai-notice";

export default {
  notice: "Odpowiedzi są generowane przez AI i mogą być błędne.",
} satisfies Translation<typeof aiNoticeMessages>;
