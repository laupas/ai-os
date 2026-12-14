import type { Translation } from "@/i18n/i18n";
import type { confirmMessages } from "@/i18n/messages/confirm";

export default {
  discardTitle: "Scartare le modifiche?",
  discardBody: "Non sono ancora salvate.",
  discard: "Scarta",
  ok: "OK",
} satisfies Translation<typeof confirmMessages>;
