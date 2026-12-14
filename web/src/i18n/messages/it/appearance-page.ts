import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Aspetto e lingua",
  description: "Salvato nel tuo account: uguale in ogni browser da cui accedi.",
  language: "Lingua",
  languageDescription: "La lingua della console e quella in cui ai-os ti scrive, su ogni canale. Gli agenti rispondono in un'altra se scrivi loro in quella.",
  followDefault: "Come l'installazione ({language})",
  mode: "Modalità",
  modeSystem: "Come il dispositivo",
  modeLight: "Chiara",
  modeDark: "Scura",
  colour: "Colore",
  colourDescription: "L'accento di pulsanti, interruttori e della pagina in cui ti trovi. Tutto il resto resta neutro.",
  previewSave: "Salva",
} satisfies Translation<typeof appearancePageMessages>;
