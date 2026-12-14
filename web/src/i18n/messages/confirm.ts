import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/confirm.ts. */
export const confirmMessages = defineMessages("confirm", {
  discardTitle: "Discard your changes?",
  discardBody: "They are not saved yet.",
  discard: "Discard",
  ok: "OK",
});
