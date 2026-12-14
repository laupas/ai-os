import type { Translation } from "@/i18n/i18n";
import type { confirmMessages } from "@/i18n/messages/confirm";

export default {
  discardTitle: "Änderungen verwerfen?",
  discardBody: "Sie sind noch nicht gespeichert.",
  discard: "Verwerfen",
  ok: "OK",
} satisfies Translation<typeof confirmMessages>;
