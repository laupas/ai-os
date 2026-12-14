import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Darstellung und Sprache",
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
} satisfies Translation<typeof appearancePageMessages>;
