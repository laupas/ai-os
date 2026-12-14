import type { Translation } from "@/i18n/i18n";
import type { workflowsRunDialogMessages } from "@/i18n/messages/workflows-run-dialog";

export default {
  started: "Avviato.",
  title: "Esegui {workflow}",
  description: "Viene eseguito come te, con i tuoi permessi; le domande ti arrivano sui tuoi canali di chat.",
  noInputs: "Non richiede input.",
  run: "Esegui",
} satisfies Translation<typeof workflowsRunDialogMessages>;
