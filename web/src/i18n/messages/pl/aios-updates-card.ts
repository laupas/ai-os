import type { Translation } from "@/i18n/i18n";
import type { aiosUpdatesCardMessages } from "@/i18n/messages/aios-updates-card";

export default {
  savedCommitted: "Zapisano i zatwierdzono (commit). Obowiązuje od razu.",
  isAvailable: "ai-os {version} jest dostępne.",
  upToDateToast: "ai-os jest aktualne.",
  title: "Aktualizacje ai-os",
  description: "Pyta GitHub o najnowsze ai-os i informuje właścicieli (Slack, Teams) raz na wersję. Nie aktualizuje się samo: ai-os nie może zastąpić własnego kontenera.",
  checkNow: "Sprawdź teraz",
  thisIs: "To jest {version}.",
  badgeAvailable: "{version} jest dostępne",
  upToDate: "aktualne",
  notChecked: "nie sprawdzono",
  whatIsNew: "Co nowego",
  toUpdate: "Aby zaktualizować: {command}",
  next: "następne {when}",
  notScheduled: "nie zaplanowano",
  lastChecked: "ostatnio sprawdzono {when}",
  onSchedule: "Sprawdzaj według harmonogramu",
  repository: "Repozytorium",
  repositoryHint: "owner/name na GitHubie: jego najnowsze wydanie albo wersja z domyślnej gałęzi. Fork podaje własne.",
  howUpdated: "Jak aktualizuje się tę instalację",
  howUpdatedHint: "Opcjonalne; podawane razem z informacją.",
} satisfies Translation<typeof aiosUpdatesCardMessages>;
