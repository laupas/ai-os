import type { Translation } from "@/i18n/i18n";
import type { listViewMessages } from "@/i18n/messages/list-view";

export default {
  nothingYet: "Noch nichts da.",
  items: "Einträge",
  resetFilters: "Filter zurücksetzen",
  filterPlaceholder: "Filtern",
  filters: "Filter",
  shownOf: "{shown} von {total}",
  order: "Reihenfolge",
  asListed: "Wie aufgelistet",
  nothingMatches: "Nichts passt.",
  itemsPerPage: "Einträge pro Seite",
  perPage: "{count} pro Seite",
  previousPage: "Vorherige Seite",
  nextPage: "Nächste Seite",
  allOf: "Alle {label}",
  chosenOf: "{count} {label}",
  showAll: "Alle {label} zeigen",
} satisfies Translation<typeof listViewMessages>;
