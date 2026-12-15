import type { Translation } from "@/i18n/i18n";
import type { settingsMailMessages } from "@/i18n/messages/settings-mail";

export default {
  held: "Wstrzymane maile",
  heldHint: "Maile, których ai-os nie przyjął: z nieznanego adresu albo nieprzechodzące kontroli autentyczności. Nigdy nie dostają odpowiedzi.",
  noHeld: "Brak wstrzymanych maili.",
  release: "Zwolnij",
  releaseHint: "Przekaż mimo to agentowi. Najpierw dodaj adres nadawcy do użytkownika.",
  released: "Zwolniono. Jeśli nadawca nadal jest nieznany, mail pozostaje wstrzymany.",
  deleteTitle: "Usunąć ten mail?",
  deleteBody: "Nie da się go odzyskać.",
  unknown_sender: "nieznany nadawca",
  not_authenticated: "nieuwierzytelniony",
  malformed: "nieczytelny",
  no_route: "brak reguły",
} satisfies Translation<typeof settingsMailMessages>;
