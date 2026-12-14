import type { Translation } from "@/i18n/i18n";
import type { aiosUpdatesCardMessages } from "@/i18n/messages/aios-updates-card";

export default {
  savedCommitted: "Gespeichert und committet. Gilt sofort.",
  isAvailable: "ai-os {version} ist verfügbar.",
  upToDateToast: "ai-os ist auf dem neuesten Stand.",
  title: "ai-os-Updates",
  description: "Fragt GitHub nach dem neuesten ai-os und sagt es den Eigentümern (Slack, Teams) einmal pro Version. Es aktualisiert nicht selbst: ai-os kann seinen eigenen Container nicht ersetzen.",
  checkNow: "Jetzt prüfen",
  thisIs: "Das ist {version}.",
  badgeAvailable: "{version} ist verfügbar",
  upToDate: "aktuell",
  notChecked: "nicht geprüft",
  whatIsNew: "Was neu ist",
  toUpdate: "Zum Aktualisieren: {command}",
  next: "nächste {when}",
  notScheduled: "nicht geplant",
  lastChecked: "zuletzt geprüft {when}",
  onSchedule: "Nach Zeitplan prüfen",
  repository: "Repository",
  repositoryHint: "owner/name auf GitHub: sein neuestes Release oder die Version auf seinem Standard-Branch. Ein Fork nennt seinen eigenen.",
  howUpdated: "Wie diese Installation aktualisiert wird",
  howUpdatedHint: "Optional; wird mit der Neuigkeit mitgeteilt.",
} satisfies Translation<typeof aiosUpdatesCardMessages>;
