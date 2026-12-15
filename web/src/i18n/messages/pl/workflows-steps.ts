import type { Translation } from "@/i18n/i18n";
import type { workflowsStepsMessages } from "@/i18n/messages/workflows-steps";

export default {
  kindAgent: "Agent",
  kindWebhook: "Webhook",
  kindSendMessage: "Wiadomość",
  kindApprove: "Zatwierdź",
  kindIf: "Jeśli",
  kindForeach: "Dla każdego",
  kindWorkflow: "Przepływ pracy",
  summaryWebhook: "wyślij do {webhook}",
  summaryMessage: "do {to} przez {via}",
  summaryIf: "jeśli {condition}",
  summaryForeach: "każdy {item} w {list}",
  summaryWorkflow: "uruchom {workflow}",
  followsItself: "Krok nie może następować po samym sobie.",
  noSuchStep: "Nie ma takiego kroku.",
  makesLoop: "To utworzyłoby pętlę.",
  summaryMessageTo: "do {to}",
} satisfies Translation<typeof workflowsStepsMessages>;
