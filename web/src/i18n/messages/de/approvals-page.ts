import type { Translation } from "@/i18n/i18n";
import type { approvalsPageMessages } from "@/i18n/messages/approvals-page";

export default {
  title: "Freigaben",
  description: "Fragen, auf die ai-os wartet, aus jedem Kanal. Die erste Antwort gilt.",
  noun: "Freigaben",
  channels: "Kanäle",
  empty: "Nichts wartet auf eine Antwort.",
  conversation: "Unterhaltung",
} satisfies Translation<typeof approvalsPageMessages>;
