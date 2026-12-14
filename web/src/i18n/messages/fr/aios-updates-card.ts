import type { Translation } from "@/i18n/i18n";
import type { aiosUpdatesCardMessages } from "@/i18n/messages/aios-updates-card";

export default {
  savedCommitted: "Enregistré et commité. S'applique immédiatement.",
  isAvailable: "ai-os {version} est disponible.",
  upToDateToast: "ai-os est à jour.",
  title: "Mises à jour d'ai-os",
  description: "Demande à GitHub la dernière version d'ai-os et la signale aux propriétaires (Slack, Teams) une fois par version. Il ne se met pas à jour tout seul : ai-os ne peut pas remplacer son propre conteneur.",
  checkNow: "Vérifier maintenant",
  thisIs: "Ceci est {version}.",
  badgeAvailable: "{version} est disponible",
  upToDate: "à jour",
  notChecked: "non vérifié",
  whatIsNew: "Nouveautés",
  toUpdate: "Pour mettre à jour : {command}",
  next: "prochaine {when}",
  notScheduled: "non planifié",
  lastChecked: "dernière vérification {when}",
  onSchedule: "Vérifier selon un planning",
  repository: "Dépôt",
  repositoryHint: "owner/name sur GitHub : sa dernière release, ou la version sur sa branche par défaut. Un fork indique le sien.",
  howUpdated: "Comment cette installation est mise à jour",
  howUpdatedHint: "Facultatif ; communiqué avec la nouvelle.",
} satisfies Translation<typeof aiosUpdatesCardMessages>;
