import type { Translation } from "@/i18n/i18n";
import type { skillsPageMessages } from "@/i18n/messages/skills-page";

export default {
  title: "Umiejętności",
  description: "Instrukcje, które agent wczytuje, gdy zadanie ich wymaga. To, który agent może używać umiejętności, ustawia się przy agencie.",
  newSkill: "Nowa umiejętność",
  noun: "umiejętności",
  facetAgents: "agenci",
  unused: "nieużywana",
  empty: "Nie ma jeszcze umiejętności.",
  usedBy: "Używana przez {agents}",
  noAgentYet: "jeszcze żadnego agenta: przyznaj ją na stronie agenta",
  duplicateWhat: "umiejętność",
  savedNextTurn: "Zapisano. Obowiązuje od następnej tury.",
  created: "Utworzono. Teraz przyznaj ją na stronie agenta.",
  deleteTitle: "Usunąć {name}?",
  deleteBody: "Agenci, którzy ją mają, stracą ją.",
  appliesNextTurn: "Obowiązuje od następnej tury.",
  nameHint: "Małe litery, cyfry i myślniki.",
  whenToUse: "Kiedy jej używać",
  whenToUseHint: "Agent czyta to, by zdecydować, czy wczytać umiejętność, więc napisz, kiedy ma zastosowanie.",
  instructions: "Instrukcje",
  instructionsHint: "Markdown, wczytywany tak, jak jest napisany.",
} satisfies Translation<typeof skillsPageMessages>;
