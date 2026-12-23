import type { Translation } from "@/i18n/i18n";
import type { aiosToolGroupsMessages } from "@/i18n/messages/aios-tool-groups";

export default {
  searchLabel: "Przeszukiwanie rozmów",
  searchHint: "Przeszukiwanie wcześniejszych rozmów bieżącego użytkownika.",
  askLabel: "Pytanie użytkownika",
  askHint: "Zadanie użytkownikowi pytania z opcjami do wyboru i czekanie na odpowiedź.",
  sendLabel: "Wysyłanie wiadomości",
  sendHint: "Pisanie do osób na kanale lub wywołanie webhooka. Może najpierw poprosić o zatwierdzenie.",
  goalsLabel: "Cele",
  goalsHint: "Śledzenie celów w wielu rozmowach i zapisywanie postępów. Utworzenie lub zakończenie celu potwierdza użytkownik.",
  artifactsLabel: "Tworzenie artefaktów",
  artifactsHint: "Utworzenie pliku, strony lub skoroszytu Excel, które użytkownik może otworzyć.",
  codeLabel: "Uruchamianie Pythona",
  codeHint: "Uruchamianie skryptu Python w piaskownicy na danych z konektorów, do dokładnych sum i sformatowanych skoroszytów Excel. Bez sieci, bez dostępu do ai-os.",
  imagesLabel: "Tworzenie obrazów",
  imagesHint: "Rysowanie obrazów usługą z Ustawienia → Obrazy lub zmiana obrazu z czatu. Każdy obraz kosztuje.",
  logsLabel: "Czytanie logów",
  logsHint: "Czytanie własnego logu ai-os.",
  waitLabel: "Czekanie",
  waitHint: "Pauza do 10 minut, potem dalsza praca, np. by ponownie sprawdzić zadanie.",
  configLabel: "Zmiana konfiguracji",
  configHint: "Wyświetlanie i czytanie agentów, umiejętności, wyzwalaczy itp.; zmiana zawsze pyta administratora.",
  otherLabel: "Inne",
  someOf: "({on} z {total})",
} satisfies Translation<typeof aiosToolGroupsMessages>;
