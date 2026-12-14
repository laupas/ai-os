import type { Translation } from "@/i18n/i18n";
import type { workflowsRunDialogMessages } from "@/i18n/messages/workflows-run-dialog";

export default {
  started: "Gestartet.",
  title: "{workflow} ausführen",
  description: "Er läuft als du, mit deinen Berechtigungen; Fragen erreichen dich auf deinen Chat-Kanälen.",
  noInputs: "Er braucht keine Eingaben.",
  run: "Ausführen",
} satisfies Translation<typeof workflowsRunDialogMessages>;
