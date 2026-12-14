import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/list-view.ts. */
export const listViewMessages = defineMessages("list-view", {
  nothingYet: "Nothing yet.",
  items: "items",
  resetFilters: "Reset filters",
  filterPlaceholder: "Filter",
  filters: "Filters",
  shownOf: "{shown} of {total}",
  order: "Order",
  asListed: "As listed",
  nothingMatches: "Nothing matches.",
  itemsPerPage: "Items per page",
  perPage: "{count} per page",
  previousPage: "Previous page",
  nextPage: "Next page",
  allOf: "All {label}",
  chosenOf: "{count} {label}",
  showAll: "Show all {label}",
});
