import { useEffect, useState } from "react";
import { tr } from "@/i18n/i18n";
import { routerMessages } from "@/i18n/messages/router";

// Hash routes (#/chat/abc): the server serves one page, and old links keep working.
// What follows a "?" in the hash is a page's own state (a list's filters), not part of the route.
function read(): string[] {
  return location.hash.replace(/^#\/?/, "").split("?")[0].split("/").filter(Boolean).map(decodeURIComponent);
}

const PARAMS_CHANGED = "aios-params";

function readParams(): URLSearchParams {
  const at = location.hash.indexOf("?");
  return new URLSearchParams(at < 0 ? "" : location.hash.slice(at + 1));
}

/** The parameters after the route in the hash (`#/connectors?states=on`), live: a page keeps its
 * filters there so they survive a reload and the back button, and a link can carry them. */
export function useHashParams(): URLSearchParams {
  const [params, setParams] = useState(readParams);
  useEffect(() => {
    const update = () => setParams(readParams());
    window.addEventListener(PARAMS_CHANGED, update);
    window.addEventListener("hashchange", update);
    return () => {
      window.removeEventListener(PARAMS_CHANGED, update);
      window.removeEventListener("hashchange", update);
    };
  }, []);
  return params;
}

/** Sets or clears (null, "", []) parameters of the current route without a new history entry or a
 * route change; a list sets a parameter once per value. */
export function setHashParams(changes: Record<string, string | string[] | null>) {
  const params = readParams();
  for (const [key, value] of Object.entries(changes)) {
    params.delete(key);
    for (const v of Array.isArray(value) ? value : [value]) if (v) params.append(key, v);
  }
  const route = location.hash.split("?")[0] || "#/";
  const query = params.toString();
  // replaceState fires no hashchange, so the route stays as it is; the event tells the lists.
  history.replaceState(history.state, "", `${location.pathname}${location.search}${route}${query ? `?${query}` : ""}`);
  window.dispatchEvent(new Event(PARAMS_CHANGED));
}

// Forms with changes not saved yet. While there is one, leaving the page asks first:
// a link, the back button or go() puts the address back and asks; closing the tab
// gets the browser's own question.
const unsaved = new Set<symbol>();
let askToLeave: () => Promise<boolean> = async () => window.confirm(tr(routerMessages)("discardChanges"));
let leaving = false;

/** The question asked before unsaved changes are left behind; the console's own dialog (see confirm.tsx). */
export function setLeaveQuestion(ask: () => Promise<boolean>) {
  askToLeave = ask;
}

/** Marks the calling form as having unsaved changes while `dirty` holds. */
export function useUnsaved(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const key = Symbol();
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    unsaved.add(key);
    window.addEventListener("beforeunload", warn);
    return () => {
      unsaved.delete(key);
      window.removeEventListener("beforeunload", warn);
    };
  }, [dirty]);
}

export function useRoute(): string[] {
  const [route, setRoute] = useState(read);
  useEffect(() => {
    let shown = location.hash;
    let asking = false;
    const update = async () => {
      if (location.hash === shown) return;
      if (unsaved.size && !leaving) {
        const target = location.hash;
        // replaceState fires no hashchange: the page stays as it is while the question is open.
        history.replaceState(null, "", shown || location.pathname + location.search);
        if (asking) return;
        asking = true;
        const leave = await askToLeave();
        asking = false;
        if (leave) goAnyway(target);
        return;
      }
      leaving = false;
      shown = location.hash;
      setRoute(read());
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}

export const href = (...parts: string[]) => "#/" + parts.map(encodeURIComponent).join("/");

export function go(...parts: string[]) {
  location.hash = href(...parts);
}

/** Navigates without asking about unsaved changes: after a save or a delete, or once the user said to discard them. */
function goAnyway(hash: string) {
  unsaved.clear();
  leaving = true;
  location.hash = hash;
}

export const goSaved = (...parts: string[]) => goAnyway(href(...parts));

// A single sign-on leaves the page and comes back to /, without the hash. The route
// it was started from is kept for the tab and taken up again once signed in.
const AFTER_SIGN_IN = "aios-after-sign-in";

/** Keeps the current route for after a sign-in that leaves the page. */
export function rememberRoute() {
  try {
    if (location.hash.startsWith("#/")) sessionStorage.setItem(AFTER_SIGN_IN, location.hash);
  } catch {
    // Without storage the console opens at its start page; nothing else is lost.
  }
}

/** Goes back to the route kept by `rememberRoute`, once. */
export function restoreRoute() {
  try {
    const hash = sessionStorage.getItem(AFTER_SIGN_IN);
    sessionStorage.removeItem(AFTER_SIGN_IN);
    if (hash?.startsWith("#/") && !location.hash) location.hash = hash;
  } catch {
    // As above.
  }
}
