import type { Translation } from "@/i18n/i18n";
import type { workflowsStepsMessages } from "@/i18n/messages/workflows-steps";

export default {
  kindAgent: "Agente",
  kindWebhook: "Webhook",
  kindSendMessage: "Messaggio",
  kindApprove: "Approva",
  kindIf: "Se",
  kindForeach: "Per ogni",
  kindWorkflow: "Workflow",
  summaryWebhook: "invia a {webhook}",
  summaryMessage: "a {to} tramite {via}",
  summaryIf: "se {condition}",
  summaryForeach: "ogni {item} in {list}",
  summaryWorkflow: "esegui {workflow}",
  followsItself: "Un passo non può seguire sé stesso.",
  noSuchStep: "Questo passo non esiste.",
  makesLoop: "Creerebbe un ciclo.",
  summaryMessageTo: "a {to}",
} satisfies Translation<typeof workflowsStepsMessages>;
