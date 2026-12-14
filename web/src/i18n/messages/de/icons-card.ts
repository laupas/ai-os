import type { Translation } from "@/i18n/i18n";
import type { iconsCardMessages } from "@/i18n/messages/icons-card";

export default {
  title: "Icons",
  description: "Die Emojis vor den Nachrichten, die ai-os selbst schreibt, auf Slack und Teams. Gilt sofort.",
  hint: "Ein Slack-Shortcode ohne Doppelpunkte, etwa sparkles oder robot_face; leer behält den Standard, aus lässt das Icon weg. Rechts steht, was Teams zeigt; ein rotes ? ist ein Name, den Teams nicht zeigen kann (ein eigenes Emoji des Slack-Workspace: ordne es unter channels.teams.emoji in aios.yaml zu).",
  saved: "Icons gespeichert und committet. Sie gelten sofort.",
  unknown: "Kein Standard-Emoji: Teams zeigt den Shortcode als Text",
  show: "Icon für {label} zeigen",
  shortcode: "Shortcode für {label}",
  started: "ai-os ist gestartet",
  trigger: "Trigger-Lauf",
  webhook: "Trigger-Lauf per Webhook",
  workflow: "Workflow-Lauf",
  backgroundAgent: "Agent, von einem anderen Agenten gestartet",
  updateAvailable: "Neue ai-os-Version verfügbar",
  storeUpdated: "Store: automatisch aktualisiert",
  storeFailed: "Store: Aktualisierung fehlgeschlagen",
  storeAvailable: "Store: neuere Versionen",
  approval: "Frage oder Freigabe",
  working: "In Arbeit",
  done: "Fertig",
  voice: "Abschrift einer Sprachnachricht",
} satisfies Translation<typeof iconsCardMessages>;
