import type { Translation } from "@/i18n/i18n";
import type { workflowsRunDialogMessages } from "@/i18n/messages/workflows-run-dialog";

export default {
  started: "Uruchomiono.",
  title: "Uruchom {workflow}",
  description: "Działa jako Ty, z Twoimi uprawnieniami; pytania docierają do Ciebie na Twoich kanałach czatu.",
  noInputs: "Nie przyjmuje danych wejściowych.",
  run: "Uruchom",
} satisfies Translation<typeof workflowsRunDialogMessages>;
