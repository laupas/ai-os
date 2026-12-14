import { Fragment, createElement, useSyncExternalStore, type ReactNode } from "react";
import { isLanguage, LANGUAGES, SOURCE, type Language } from "@/i18n/languages";
import type { Namespace } from "@/i18n/messages/namespaces";

/** One text. A plural is picked by `Intl.PluralRules` from the `count` variable:
 * English needs `one` and `other`, Polish `one`, `few`, `many` and `other`. */
export type Message = string | { zero?: string; one?: string; two?: string; few?: string; many?: string; other: string };

/** A namespace: its name and its English texts, the source. The other languages are in
 * `messages/<language>/<namespace>.ts`, each loaded with its language (`loadLanguage`),
 * so the console carries English and the one language it shows, not all five. */
export interface Messages<K extends string> {
  ns: Namespace;
  en: Record<K, Message>;
}

/** One namespace in another language: exactly the source's keys, which the type checks
 * (`satisfies`), so a missing or stray translation fails the build. */
export type Translation<M> = M extends Messages<infer K> ? Record<K, Message> : never;

/** Every namespace in one language (`messages/<language>/index.ts`). */
export type Catalog = Record<Namespace, Record<string, Message>>;

export type Vars = Record<string, string | number | null | undefined>;
export type RichVars = Record<string, ReactNode>;

export interface Translate<K extends string> {
  /** The text for `key` in the current language, `{name}` replaced from `vars`. */
  (key: K, vars?: Vars): string;
  /** The same with React nodes in the placeholders (a link, a bold word). */
  rich(key: K, vars: RichVars): ReactNode;
}

/** Declares a namespace by its name (listed in messages/namespaces.ts) and its English texts. */
export function defineMessages<K extends string>(ns: Namespace, en: Record<K, Message>): Messages<K> {
  return { ns, en };
}

// Each language other than English is one chunk, fetched the first time it is shown.
const LOADERS: Record<Exclude<Language, "en">, () => Promise<{ default: Catalog }>> = {
  de: () => import("@/i18n/messages/de/index"),
  fr: () => import("@/i18n/messages/fr/index"),
  it: () => import("@/i18n/messages/it/index"),
  pl: () => import("@/i18n/messages/pl/index"),
};
const catalogs: Partial<Record<Language, Catalog>> = {};

/** Fetches a language's texts, once. Fails soft: without them the console stays English. */
export async function loadLanguage(lang: Language): Promise<boolean> {
  if (lang === SOURCE || catalogs[lang]) return true;
  try {
    catalogs[lang] = (await LOADERS[lang as Exclude<Language, "en">]()).default;
    return true;
  } catch {
    return false;
  }
}

// The current language lives here, outside React, so plain functions (a toast, a
// label table) can read it too. localStorage keeps a copy for the first paint and the
// sign-in page, before the account is known; the account's choice wins once it is.
const KEY = "aios-language";
const listeners = new Set<() => void>();

function stored(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

/** Before any choice: the browser's own language, if ai-os speaks it. */
function fromBrowser(): Language {
  for (const tag of navigator.languages ?? [navigator.language]) {
    const code = tag?.slice(0, 2).toLowerCase();
    if (isLanguage(code)) return code;
  }
  return SOURCE;
}

let current: Language = (() => {
  const saved = stored();
  return isLanguage(saved) ? saved : fromBrowser();
})();
document.documentElement.lang = current;

export function language(): Language {
  return current;
}

/** For `Intl` and `toLocaleString`: the console's language rather than the browser's. */
export function locale(): string {
  return current;
}

/** Shows the console in `next` from now on, once its texts are here (no saving: see
 * lib/language.ts). The last one asked for wins when two are loading. */
let wanted: Language | null = null;
export async function showLanguage(next: Language) {
  wanted = next;
  if (!(await loadLanguage(next)) || wanted !== next || next === current) return;
  current = next;
  document.documentElement.lang = next;
  try {
    localStorage.setItem(KEY, next);
  } catch {
    // Not kept past this page; it still applies now.
  }
  listeners.forEach((notify) => notify());
}

const subscribe = (notify: () => void) => {
  listeners.add(notify);
  return () => {
    listeners.delete(notify);
  };
};

export function useLanguage(): Language {
  return useSyncExternalStore(subscribe, () => current);
}

const plurals = new Map<string, Intl.PluralRules>();

function pick(message: Message, lang: Language, vars?: Vars | RichVars): string {
  if (typeof message === "string") return message;
  const count = Number(vars?.count ?? 0);
  let rules = plurals.get(lang);
  if (!rules) plurals.set(lang, (rules = new Intl.PluralRules(lang)));
  const form = count === 0 && message.zero !== undefined ? "zero" : rules.select(count);
  return message[form] ?? message.other;
}

function lookup<K extends string>(messages: Messages<K>, key: K, lang: Language, vars?: Vars | RichVars): string {
  const message = catalogs[lang]?.[messages.ns]?.[key] ?? messages.en[key];
  return message === undefined ? key : pick(message, lang, vars);
}

const PLACEHOLDER = /\{(\w+)\}/g;

function fill(text: string, vars?: Vars): string {
  if (!vars) return text;
  return text.replace(PLACEHOLDER, (whole, name: string) => {
    const value = vars[name];
    return value === undefined || value === null ? whole : typeof value === "number" ? value.toLocaleString(current) : value;
  });
}

function fillRich(text: string, vars: RichVars): ReactNode {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(PLACEHOLDER)) {
    parts.push(text.slice(last, match.index));
    const value = vars[match[1]];
    parts.push(value === undefined ? match[0] : createElement(Fragment, { key: parts.length }, value));
    last = match.index! + match[0].length;
  }
  parts.push(text.slice(last));
  return parts;
}

function translator<K extends string>(messages: Messages<K>, lang: Language): Translate<K> {
  const t = ((key: K, vars?: Vars) => fill(lookup(messages, key, lang, vars), vars)) as Translate<K>;
  t.rich = (key: K, vars: RichVars) => fillRich(lookup(messages, key, lang, vars), vars);
  return t;
}

/** In a component: `const t = useT(chatMessages)`. Re-renders when the language changes. */
export function useT<K extends string>(messages: Messages<K>): Translate<K> {
  return translator(messages, useLanguage());
}

/** Outside a component (a toast, a constant built on demand): the current language. */
export function tr<K extends string>(messages: Messages<K>): Translate<K> {
  return translator(messages, current);
}

export { LANGUAGES };
