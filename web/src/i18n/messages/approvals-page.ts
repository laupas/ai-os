import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/approvals-page.ts. */
export const approvalsPageMessages = defineMessages("approvals-page", {
  title: "Approvals",
  description: "Questions ai-os is waiting on, from every channel. The first answer wins.",
  noun: "approvals",
  channels: "channels",
  empty: "Nothing is waiting for an answer.",
  conversation: "conversation",
});
