import type { Translation } from "@/i18n/i18n";
import type { confirmMessages } from "@/i18n/messages/confirm";

export default {
  discardTitle: "Odrzucić Twoje zmiany?",
  discardBody: "Nie są jeszcze zapisane.",
  discard: "Odrzuć",
  ok: "OK",
} satisfies Translation<typeof confirmMessages>;
