import type { Translation } from "@/i18n/i18n";
import type { approvalsPageMessages } from "@/i18n/messages/approvals-page";

export default {
  title: "Approbations",
  description: "Les questions auxquelles ai-os attend une réponse, sur tous les canaux. La première réponse l'emporte.",
  noun: "approbations",
  channels: "canaux",
  empty: "Rien n'attend de réponse.",
  conversation: "conversation",
} satisfies Translation<typeof approvalsPageMessages>;
