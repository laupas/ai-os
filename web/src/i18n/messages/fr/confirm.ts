import type { Translation } from "@/i18n/i18n";
import type { confirmMessages } from "@/i18n/messages/confirm";

export default {
  discardTitle: "Abandonner vos modifications ?",
  discardBody: "Elles ne sont pas encore enregistrées.",
  discard: "Abandonner",
  ok: "OK",
} satisfies Translation<typeof confirmMessages>;
