import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Persönliche Einstellungen",
  description: "In deinem Konto gespeichert: gleich in jedem Browser, in dem du dich anmeldest.",
  language: "Sprache",
  languageDescription: "Die Sprache der Konsole und die, in der ai-os dir auf jedem Kanal schreibt. Schreibst du einem Agenten in einer anderen, antwortet er in dieser.",
  followDefault: "Wie die Installation ({language})",
  mode: "Modus",
  modeSystem: "Wie das Gerät",
  modeLight: "Hell",
  modeDark: "Dunkel",
  colour: "Farbe",
  colourDescription: "Die Akzentfarbe von Schaltflächen, Schaltern und der Seite, auf der du bist. Alles andere bleibt neutral.",
  previewSave: "Speichern",
  reach: "Wo ai-os dich erreicht",
  reachDescription: "Für Unterhaltungen, die du nicht selbst begonnen hast. Hier in der Konsole sind sie immer auch; die Konsole meldet sich nicht von selbst.",
  reachRuns: "Läufe",
  reachRunsHint: "Der Lauf eines Triggers und ein Agent, den ein anderer Agent gestartet hat.",
  reachQuestions: "Fragen",
  reachQuestionsHint: "Ein Workflow, der eine Antwort von dir braucht oder fehlgeschlagen ist.",
  reachEvery: "Auf jedem Kanal",
  reachChoose: "Nur auf den angekreuzten Kanälen",
  reachConsoleOnly: "Keiner angekreuzt: nur hier in der Konsole.",
  reachNoChannels: "ai-os kann auf keinem Chat-Kanal eine Unterhaltung mit dir beginnen, deshalb kommt alles hier in die Konsole.",
  reachFallback: "Erreicht dich keiner der angekreuzten Kanäle mehr, wird jeder Kanal verwendet, damit nichts verloren geht.",
} satisfies Translation<typeof appearancePageMessages>;
