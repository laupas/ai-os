import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Apparence et langue",
  description: "Enregistré dans votre compte : identique dans chaque navigateur où vous vous connectez.",
  language: "Langue",
  languageDescription: "La langue de la console, et celle dans laquelle ai-os vous écrit, sur chaque canal. Les agents répondent dans une autre si vous leur écrivez dans celle-ci.",
  followDefault: "Comme l'installation ({language})",
  mode: "Mode",
  modeSystem: "Comme l'appareil",
  modeLight: "Clair",
  modeDark: "Sombre",
  colour: "Couleur",
  colourDescription: "L'accent des boutons, des interrupteurs et de la page où vous êtes. Tout le reste reste neutre.",
  previewSave: "Enregistrer",
} satisfies Translation<typeof appearancePageMessages>;
