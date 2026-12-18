import * as Menu from "@radix-ui/react-dropdown-menu";
import { Check, ChevronDown, ChevronLeft, ChevronRight, Search, SlidersHorizontal } from "lucide-react";
import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Empty } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { listViewMessages } from "@/i18n/messages/list-view";
import { setHashParams, useHashParams } from "@/lib/router";
import { cn } from "@/lib/utils";

/** A filter by one property: a menu offering every value the items have, several at once. */
export interface Facet<T> {
  label: string;
  /** Its name in the page address; the label is translated, so it cannot be. Default: `f<position>`. */
  id?: string;
  value: (item: T) => string | string[] | null | undefined;
  /** Fixed options in this order; otherwise every value present, sorted. */
  options?: string[];
  /** How a value is shown, when the value itself is a key rather than words. */
  optionLabel?: (value: string) => string;
}

/** An order the list can be shown in, besides the one the page gave. */
export interface Sort<T> {
  label: string;
  /** Its value in the page address, as for a facet. Default: `s<position>`. */
  id?: string;
  compare: (a: T, b: T) => number;
}

const PAGE_SIZES = [10, 20, 50, 100];

const facetId = <T,>(f: Facet<T>, i: number) => f.id ?? `f${i}`;
const sortId = <T,>(s: Sort<T>, i: number) => s.id ?? `s${i}`;

const values = (v: string | string[] | null | undefined) => (v == null ? [] : Array.isArray(v) ? v : [v]);

/** Compares by a text, ignoring case, for `Sort.compare`. */
export const byText =
  <T,>(of: (item: T) => string | null | undefined) =>
  (a: T, b: T) =>
    (of(a) ?? "").localeCompare(of(b) ?? "", undefined, { sensitivity: "base", numeric: true });

/** Compares by a time, newest first and missing ones last, for `Sort.compare`. */
export const byNewest =
  <T,>(of: (item: T) => string | null | undefined) =>
  (a: T, b: T) =>
    (of(b) ?? "").localeCompare(of(a) ?? "");

const typing = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));

/** The list every page shares: a search box, a menu per facet, an order, how many match,
 * and pages. How an item looks stays the page's own (`children`).
 *
 * Search, filters, order and page live in the address (`#/connectors?states=on`), so they
 * survive a reload and the back button and can be linked to; `param` keeps two lists on one
 * page apart. `/` jumps to the search box.
 *
 * Filtering and paging happen here, on what the page loaded: every list in the
 * console is small enough to come in one request. */
export function ListView<T>({
  items,
  keyOf,
  text,
  facets = [],
  sorts = [],
  pageSize = 20,
  empty,
  noun,
  param = "",
  className,
  children,
}: {
  items: T[];
  keyOf: (item: T) => string;
  /** The text the search box looks in; no search box without it. */
  text?: (item: T) => string;
  facets?: Facet<T>[];
  /** Orders to offer; the order of `items` is the first, "as listed". */
  sorts?: Sort<T>[];
  pageSize?: number;
  /** Shown when there are no items at all, as opposed to none matching. */
  empty?: ReactNode;
  /** What the count counts, in the plural ("connectors"). */
  noun?: string;
  /** Prefix of this list's parameters in the address, for a page with more than one list. */
  param?: string;
  /** For the element holding the items, a grid with gaps by default. */
  className?: string;
  children: (item: T) => ReactNode;
}) {
  const t = useT(listViewMessages);
  const params = useHashParams();
  const key = (name: string) => `${param}${name}`;
  const query = params.get(key("q")) ?? "";
  // Keyed by label in here; in the address by id, which does not change with the language.
  const chosen = Object.fromEntries(facets.map((f, i) => [f.label, params.getAll(key(facetId(f, i)))]));
  const sort = sorts.find((s, i) => sortId(s, i) === params.get(key("sort")));
  const page = Math.max(0, Number(params.get(key("page")) ?? 1) - 1) || 0;
  const [size, setSize] = useState(pageSize);
  const search = useRef<HTMLInputElement>(null);

  // "/" focuses the search box of the list that is on screen, unless one is typing already.
  useEffect(() => {
    if (!text) return;
    const jump = (event: KeyboardEvent) => {
      if (event.key !== "/" || event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || typing(event.target)) return;
      const box = search.current;
      if (!box || box.offsetParent === null) return;
      event.preventDefault();
      box.focus();
    };
    window.addEventListener("keydown", jump);
    return () => window.removeEventListener("keydown", jump);
  }, [text]);

  const options = useMemo(
    () => facets.map((f) => f.options ?? [...new Set(items.flatMap((i) => values(f.value(i))))].sort()),
    [facets, items],
  );
  const needle = query.trim().toLowerCase();
  const matchesText = (item: T) => !needle || !text || text(item).toLowerCase().includes(needle);
  // Within a facet any chosen value will do; across facets all must hold.
  const matchesFacet = (item: T, f: Facet<T>) => !chosen[f.label].length || values(f.value(item)).some((v) => chosen[f.label].includes(v));
  const shown = items.filter((item) => matchesText(item) && facets.every((f) => matchesFacet(item, f)));
  if (sort) shown.sort(sort.compare);
  // How many an option would show, given the search and the other facets.
  const counts = facets.map((f) => {
    const n = new Map<string, number>();
    for (const item of items) {
      if (!matchesText(item) || !facets.every((g) => g === f || matchesFacet(item, g))) continue;
      for (const v of new Set(values(f.value(item)))) n.set(v, (n.get(v) ?? 0) + 1);
    }
    return n;
  });
  const pages = Math.max(1, Math.ceil(shown.length / size));
  // A list that shrank (a filter, a delete) must not strand the view past its end.
  const current = Math.min(page, pages - 1);
  const filtering = Boolean(needle) || facets.some((f) => chosen[f.label].length);
  // A facet with one value has nothing to choose between; it shows again once chosen.
  const shownFacets = facets.map((f, i) => ({ f, i })).filter(({ f, i }) => options[i].length > 1 || chosen[f.label].length);
  // Facets and order fold away behind a button; open from the start while one is in use.
  const active = facets.filter((f) => chosen[f.label].length).length + (sort ? 1 : 0);
  const [open, setOpen] = useState(active > 0);
  const setPage = (n: number) => setHashParams({ [key("page")]: n > 0 ? String(n + 1) : null });
  const choose = (id: string, picked: string[]) => setHashParams({ [key(id)]: picked, [key("page")]: null });
  const reset = () => setHashParams(Object.fromEntries([key("q"), key("page"), ...facets.map((f, i) => key(facetId(f, i)))].map((k) => [k, null])));
  const resetButton = (
    <button className="text-sm text-muted-foreground underline underline-offset-2 hover:text-foreground" onClick={reset}>
      {t("resetFilters")}
    </button>
  );
  return (
    <div className="space-y-3">
      {text || shownFacets.length || sorts.length ? (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            {text ? (
              <div className="relative min-w-0 flex-1">
                <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  ref={search}
                  className="pr-8 pl-9"
                  placeholder={t("filterPlaceholder")}
                  value={query}
                  onChange={(e) => setHashParams({ [key("q")]: e.target.value, [key("page")]: null })}
                  onKeyDown={(e) => {
                    if (e.key === "Escape" && query) {
                      e.preventDefault();
                      setHashParams({ [key("q")]: null, [key("page")]: null });
                    }
                  }}
                />
                {query ? null : (
                  <kbd className="pointer-events-none absolute top-1/2 right-2.5 hidden -translate-y-1/2 rounded border px-1.5 text-[10px] text-muted-foreground sm:block">/</kbd>
                )}
              </div>
            ) : null}
            {shownFacets.length || sorts.length ? (
              <Button variant="outline" className={cn("shrink-0", text ? null : "mr-auto")} onClick={() => setOpen(!open)} aria-expanded={open}>
                <SlidersHorizontal />
                <span className="hidden sm:inline">{t("filters")}</span>
                {active ? <span className="rounded-full bg-primary px-1.5 text-xs leading-5 text-primary-foreground tabular-nums">{active}</span> : null}
                <ChevronDown className={cn("transition-transform", open ? "rotate-180" : null)} />
              </Button>
            ) : null}
            <span className="flex shrink-0 items-center gap-3 pl-1 text-sm whitespace-nowrap text-muted-foreground tabular-nums">
              {filtering ? <span className="hidden sm:inline">{resetButton}</span> : null}
              <span>
                {filtering ? t("shownOf", { shown: shown.length, total: items.length }) : items.length} <span className="hidden sm:inline">{noun ?? t("items")}</span>
              </span>
            </span>
          </div>
          {open && (shownFacets.length || sorts.length) ? (
            <div className="flex flex-wrap items-center gap-2">
              {shownFacets.map(({ f, i }) => (
                <FacetMenu key={f.label} label={f.label} optionLabel={f.optionLabel} options={options[i]} counts={counts[i]} chosen={chosen[f.label]} onChange={(v) => choose(facetId(f, i), v)} />
              ))}
              {sorts.length ? (
                <NativeSelect className="w-auto min-w-32" value={sort ? sortId(sort, sorts.indexOf(sort)) : ""} onChange={(e) => setHashParams({ [key("sort")]: e.target.value })} aria-label={t("order")}>
                  <option value="">{t("asListed")}</option>
                  {sorts.map((s, i) => (
                    <option key={sortId(s, i)} value={sortId(s, i)}>
                      {s.label}
                    </option>
                  ))}
                </NativeSelect>
              ) : null}
              {filtering ? <span className="sm:hidden">{resetButton}</span> : null}
            </div>
          ) : null}
        </div>
      ) : null}
      {items.length === 0 ? (
        <Empty>{empty ?? t("nothingYet")}</Empty>
      ) : shown.length === 0 ? (
        <Empty>
          <span className="flex flex-col items-center gap-2">
            {t("nothingMatches")}
            {filtering ? resetButton : null}
          </span>
        </Empty>
      ) : (
        <div className={cn("grid grid-cols-1 gap-3", className)}>
          {shown.slice(current * size, (current + 1) * size).map((item) => (
            <Fragment key={keyOf(item)}>{children(item)}</Fragment>
          ))}
        </div>
      )}
      {/* Offered once a list is longer than the smallest page, so it can be made shorter as well as longer. */}
      {shown.length > PAGE_SIZES[0] ? (
        <div className="flex flex-wrap items-center justify-center gap-2">
          <NativeSelect
            className="w-auto"
            value={size}
            onChange={(e) => {
              // Keep the first item on screen in view rather than jumping back to the start.
              const first = current * size;
              const next = Number(e.target.value);
              setSize(next);
              setPage(Math.floor(first / next));
            }}
            aria-label={t("itemsPerPage")}
          >
            {[...new Set([...PAGE_SIZES, pageSize])]
              .sort((a, b) => a - b)
              .map((n) => (
                <option key={n} value={n}>
                  {t("perPage", { count: n })}
                </option>
              ))}
          </NativeSelect>
          <Button variant="outline" size="icon" disabled={current === 0} onClick={() => setPage(current - 1)} aria-label={t("previousPage")}>
            <ChevronLeft />
          </Button>
          <span className="text-sm text-muted-foreground tabular-nums">
            {current + 1} / {pages}
          </span>
          <Button variant="outline" size="icon" disabled={current >= pages - 1} onClick={() => setPage(current + 1)} aria-label={t("nextPage")}>
            <ChevronRight />
          </Button>
        </div>
      ) : null}
    </div>
  );
}

/** One facet's menu: a value or several, each with how many it would show. */
function FacetMenu({
  label,
  optionLabel,
  options,
  counts,
  chosen,
  onChange,
}: {
  label: string;
  optionLabel?: (value: string) => string;
  options: string[];
  counts: Map<string, number>;
  chosen: string[];
  onChange: (picked: string[]) => void;
}) {
  const t = useT(listViewMessages);
  const show = optionLabel ?? ((value: string) => value);
  const title = chosen.length === 0 ? t("allOf", { label }) : chosen.length === 1 ? show(chosen[0]) : t("chosenOf", { count: chosen.length, label });
  const toggle = (option: string, on: boolean) => onChange(on ? [...chosen, option] : chosen.filter((c) => c !== option));
  return (
    <Menu.Root modal={false}>
      <Menu.Trigger
        className={cn(
          "flex h-9 max-w-56 min-w-32 items-center gap-2 rounded-md border border-input bg-transparent px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 pointer-coarse:h-11 dark:bg-input/30",
          chosen.length ? "border-primary/60" : null,
        )}
        aria-label={label}
      >
        <span className="flex-1 truncate text-left">{title}</span>
        <ChevronDown className="size-4 shrink-0 text-muted-foreground" />
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content
          align="start"
          sideOffset={4}
          className="z-50 max-h-80 min-w-48 overflow-y-auto rounded-md border bg-popover p-1 text-sm text-popover-foreground shadow-md"
        >
          {options.map((o) => {
            const on = chosen.includes(o);
            const n = counts.get(o) ?? 0;
            return (
              <Menu.CheckboxItem
                key={o}
                checked={on}
                // Stays open, so several can be picked in a row.
                onSelect={(e) => e.preventDefault()}
                onCheckedChange={(v) => toggle(o, v === true)}
                className={cn(
                  "flex cursor-pointer items-center gap-2 rounded-sm px-2 py-1.5 outline-none select-none data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground",
                  !n && !on ? "text-muted-foreground" : null,
                )}
              >
                <span className="flex size-4 items-center justify-center">{on ? <Check className="size-4" /> : null}</span>
                <span className="flex-1 truncate">{show(o)}</span>
                <span className="text-xs text-muted-foreground tabular-nums">{n}</span>
              </Menu.CheckboxItem>
            );
          })}
          {chosen.length ? (
            <>
              <Menu.Separator className="my-1 h-px bg-border" />
              <Menu.Item className="cursor-pointer rounded-sm px-2 py-1.5 text-muted-foreground outline-none data-[highlighted]:bg-accent" onSelect={() => onChange([])}>
                {t("showAll", { label })}
              </Menu.Item>
            </>
          ) : null}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  );
}
