import type { Translation } from "@/i18n/i18n";
import type { appearancePageMessages } from "@/i18n/messages/appearance-page";

export default {
  title: "Ustawienia osobiste",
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
  reach: "Gdzie ai-os cię znajdzie",
  reachDescription: "Dla rozmów, których nie zaczynasz sam. Zawsze są też tutaj w konsoli; konsola nie przyciąga uwagi.",
  reachRuns: "Uruchomienia",
  reachRunsHint: "Uruchomienie wyzwalacza oraz agent uruchomiony przez innego agenta.",
  reachQuestions: "Pytania",
  reachQuestionsHint: "Workflow, który potrzebuje twojej odpowiedzi albo się nie powiódł.",
  reachEvery: "Na każdym kanale",
  reachChoose: "Tylko na zaznaczonych kanałach",
  reachConsoleOnly: "Nic nie zaznaczono: tylko tutaj w konsoli.",
  reachNoChannels: "ai-os nie może zacząć z tobą rozmowy na żadnym kanale czatu, więc wszystko trafia tutaj do konsoli.",
  reachFallback: "Jeśli żaden z zaznaczonych kanałów nie może cię już znaleźć, używany jest każdy kanał, żeby nic nie przepadło.",
} satisfies Translation<typeof appearancePageMessages>;
