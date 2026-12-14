import type { Translation } from "@/i18n/i18n";
import type { approvalsPageMessages } from "@/i18n/messages/approvals-page";

export default {
  title: "Zatwierdzenia",
  description: "Pytania, na które ai-os czeka, ze wszystkich kanałów. Wygrywa pierwsza odpowiedź.",
  noun: "zatwierdzeń",
  channels: "kanały",
  empty: "Nic nie czeka na odpowiedź.",
  conversation: "rozmowa",
} satisfies Translation<typeof approvalsPageMessages>;
