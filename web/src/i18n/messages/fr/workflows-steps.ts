import type { Translation } from "@/i18n/i18n";
import type { workflowsStepsMessages } from "@/i18n/messages/workflows-steps";

export default {
  kindAgent: "Agent",
  kindWebhook: "Webhook",
  kindSendMessage: "Message",
  kindApprove: "Approuver",
  kindIf: "Si",
  kindForeach: "Pour chaque",
  kindWorkflow: "Workflow",
  summaryWebhook: "envoyer à {webhook}",
  summaryMessage: "à {to} via {via}",
  summaryIf: "si {condition}",
  summaryForeach: "chaque {item} dans {list}",
  summaryWorkflow: "exécuter {workflow}",
  followsItself: "Une étape ne peut pas se suivre elle-même.",
  noSuchStep: "Cette étape n'existe pas.",
  makesLoop: "Cela créerait une boucle.",
  summaryMessageTo: "à {to}",
} satisfies Translation<typeof workflowsStepsMessages>;
