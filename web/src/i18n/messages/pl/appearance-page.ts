import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Wygląd i język",
  description: "Zapisane na Twoim koncie: takie samo w każdej przeglądarce, w której się logujesz.",
  language: "Język",
  languageDescription: "Język konsoli oraz ten, w którym ai-os pisze do Ciebie na każdym kanale. Agenci odpowiadają w innym, jeśli w nim do nich napiszesz.",
  followDefault: "Jak w instalacji ({language})",
  mode: "Tryb",
  modeSystem: "Jak urządzenie",
  modeLight: "Jasny",
  modeDark: "Ciemny",
  colour: "Kolor",
  colourDescription: "Akcent przycisków, przełączników i strony, na której jesteś. Cała reszta pozostaje neutralna.",
  previewSave: "Zapisz",
} satisfies Translation<typeof appearancePageMessages>;
