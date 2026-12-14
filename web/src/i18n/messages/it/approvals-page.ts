import type { Translation } from "@/i18n/i18n";
import type { approvalsPageMessages } from "@/i18n/messages/approvals-page";

export default {
  title: "Approvazioni",
  description: "Le domande a cui ai-os aspetta una risposta, da ogni canale. Vale la prima risposta.",
  noun: "approvazioni",
  channels: "canali",
  empty: "Niente aspetta una risposta.",
  conversation: "conversazione",
} satisfies Translation<typeof approvalsPageMessages>;
