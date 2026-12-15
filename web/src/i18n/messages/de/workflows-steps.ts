import type { Translation } from "@/i18n/i18n";
import type { workflowsStepsMessages } from "@/i18n/messages/workflows-steps";

export default {
  kindAgent: "Agent",
  kindWebhook: "Webhook",
  kindSendMessage: "Nachricht",
  kindApprove: "Freigeben",
  kindIf: "Wenn",
  kindForeach: "Für jedes",
  kindWorkflow: "Workflow",
  summaryWebhook: "an {webhook} senden",
  summaryMessage: "an {to} über {via}",
  summaryIf: "wenn {condition}",
  summaryForeach: "jedes {item} in {list}",
  summaryWorkflow: "{workflow} ausführen",
  followsItself: "Ein Schritt kann nicht auf sich selbst folgen.",
  noSuchStep: "Diesen Schritt gibt es nicht.",
  makesLoop: "Das ergäbe eine Schleife.",
  summaryMessageTo: "an {to}",
} satisfies Translation<typeof workflowsStepsMessages>;
