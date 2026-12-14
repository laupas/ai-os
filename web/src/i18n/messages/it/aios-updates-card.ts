import type { Translation } from "@/i18n/i18n";
import type { aiosUpdatesCardMessages } from "@/i18n/messages/aios-updates-card";

export default {
  savedCommitted: "Salvato e committato. Si applica subito.",
  isAvailable: "ai-os {version} è disponibile.",
  upToDateToast: "ai-os è aggiornato.",
  title: "Aggiornamenti di ai-os",
  description: "Chiede a GitHub l'ai-os più recente e lo comunica ai proprietari (Slack, Teams) una volta per versione. Non si aggiorna da solo: ai-os non può sostituire il proprio container.",
  checkNow: "Controlla ora",
  thisIs: "Questo è {version}.",
  badgeAvailable: "{version} è disponibile",
  upToDate: "aggiornato",
  notChecked: "non controllato",
  whatIsNew: "Novità",
  toUpdate: "Per aggiornare: {command}",
  next: "prossimo {when}",
  notScheduled: "non pianificato",
  lastChecked: "ultimo controllo {when}",
  onSchedule: "Controlla secondo una pianificazione",
  repository: "Repository",
  repositoryHint: "owner/name su GitHub: la sua release più recente, o la versione sul suo branch predefinito. Un fork indica il proprio.",
  howUpdated: "Come si aggiorna questa installazione",
  howUpdatedHint: "Facoltativo; comunicato insieme alla novità.",
} satisfies Translation<typeof aiosUpdatesCardMessages>;
