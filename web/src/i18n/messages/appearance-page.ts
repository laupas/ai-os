import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/appearance-page.ts. */
export const appearancePageMessages = defineMessages("appearance-page", {
  title: "Appearance and language",
  description: "Kept with your account: the same in every browser you sign in from.",
  language: "Language",
  languageDescription: "The console's language, and the one ai-os writes to you in, on every channel. Agents answer in another if you write to them in it.",
  followDefault: "Like the installation ({language})",
  mode: "Mode",
  modeSystem: "Like the device",
  modeLight: "Light",
  modeDark: "Dark",
  colour: "Colour",
  colourDescription: "The accent of buttons, switches and the page you are on. Everything else stays neutral.",
  previewSave: "Save",
});
