import type { Translation } from "@/i18n/i18n";
import type { listViewMessages } from "@/i18n/messages/list-view";

export default {
  nothingYet: "Na razie nic tu nie ma.",
  items: "elementy",
  resetFilters: "Wyczyść filtry",
  filterPlaceholder: "Filtruj",
  filters: "Filtry",
  shownOf: "{shown} z {total}",
  order: "Kolejność",
  asListed: "Jak na liście",
  nothingMatches: "Nic nie pasuje.",
  itemsPerPage: "Elementów na stronę",
  perPage: "{count} na stronę",
  previousPage: "Poprzednia strona",
  nextPage: "Następna strona",
  allOf: "Wszystkie: {label}",
  chosenOf: "{count} {label}",
  showAll: "Pokaż wszystkie: {label}",
} satisfies Translation<typeof listViewMessages>;
