import type { Translation } from "@/i18n/i18n";
import type { listViewMessages } from "@/i18n/messages/list-view";

export default {
  nothingYet: "Ancora niente.",
  items: "elementi",
  resetFilters: "Azzera i filtri",
  filterPlaceholder: "Filtra",
  filters: "Filtri",
  shownOf: "{shown} di {total}",
  order: "Ordine",
  asListed: "Come elencato",
  nothingMatches: "Nessun risultato.",
  itemsPerPage: "Elementi per pagina",
  perPage: "{count} per pagina",
  previousPage: "Pagina precedente",
  nextPage: "Pagina successiva",
  allOf: "Tutti: {label}",
  chosenOf: "{count} {label}",
  showAll: "Mostra tutti: {label}",
} satisfies Translation<typeof listViewMessages>;
