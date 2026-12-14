import type { Translation } from "@/i18n/i18n";
import type { workflowsRunDialogMessages } from "@/i18n/messages/workflows-run-dialog";

export default {
  started: "Démarré.",
  title: "Exécuter {workflow}",
  description: "Il s'exécute en votre nom, avec vos autorisations ; les questions vous parviennent sur vos canaux de chat.",
  noInputs: "Il ne prend aucune entrée.",
  run: "Exécuter",
} satisfies Translation<typeof workflowsRunDialogMessages>;
