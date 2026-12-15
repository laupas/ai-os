import type { Translation } from "@/i18n/i18n";
import type { accountBoxMessages } from "@/i18n/messages/account-box";

export default {
  appearanceLink: "Ustawienia osobiste",
  appearanceLinkTitle: "Ustawienia osobiste: tryb, motyw kolorystyczny, język i gdzie ai-os cię znajdzie",
  password: "Hasło",
  browsers: "Przeglądarki",
  signOut: "Wyloguj się",
  versionTitle: "Wersja ai-os i commit, z którego została zbudowana",
  available: "{version} dostępna",
  browsersTitle: "Gdzie jesteś zalogowany",
  browsersDescription: "Wyloguj przeglądarkę, której już nie używasz, albo wszystkie poza tą.",
  appearance: "Wygląd",
  themeSystem: "Jak urządzenie",
  themeLight: "Jasny",
  themeDark: "Ciemny",
  passwordChanged: "Hasło zmienione. Inne przeglądarki zostały wylogowane.",
  changeTitle: "Zmień swoje hasło",
  changeDescription: "Do logowania w tej konsoli. Co najmniej 8 znaków.",
  currentPassword: "Obecne hasło",
  newPassword: "Nowe hasło",
  again: "Powtórz",
  notSame: "Nie są takie same.",
  change: "Zmień",
} satisfies Translation<typeof accountBoxMessages>;
