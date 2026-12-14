import type { Translation } from "@/i18n/i18n";
import type { installedVersionMessages } from "@/i18n/messages/installed-version";

export default {
  aAgent: "agenta",
  aSkill: "umiejętność",
  aConnector: "konektor",
  aTrigger: "wyzwalacz",
  aWorkflow: "przepływ pracy",
  notLinked: "Nie zainstalowano ze Sklepu, ale {url} też oferuje {kind} {id}. Połącz to ze Sklepem, aby pokazać, skąd pochodzi, i otrzymywać aktualizacje.",
  alsoIn: "także w {where}",
  fromStore: "Ze Sklepu: {url}",
  template: ", szablon {name}",
  installed: ", zainstalowano {when} przez {by}",
  copyOf: "z {name}",
  newer: "W Sklepie jest nowsza wersja",
  available: "{version} dostępna",
} satisfies Translation<typeof installedVersionMessages>;
