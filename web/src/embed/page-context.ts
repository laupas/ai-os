// What the page around the frame tells the agent: `ctx_<name>=…` in the frame's
// address (all a SharePoint Embed web part can do), and a message a script of the
// page posts: `frame.contentWindow.postMessage({type: "aios-embed-context", page: {…}}, "<ai-os origin>")`.
// The server keeps only the names the embed declares, so anything else is dropped.

import { useEffect, useState } from "react";

const PREFIX = "ctx_";
export const MESSAGE_TYPE = "aios-embed-context";

function fromAddress(): Record<string, string> {
  const values: Record<string, string> = {};
  new URLSearchParams(location.search).forEach((value, key) => {
    if (key.startsWith(PREFIX) && key.length > PREFIX.length) values[key.slice(PREFIX.length)] = value;
  });
  return values;
}

/** Whether `origin` is one of `allowed` (`https://*.host` covers its subdomains). */
export function originAllowed(origin: string, allowed: string[]): boolean {
  return allowed.some((pattern) => {
    if (!pattern.includes("*.")) return pattern === origin;
    const [scheme, host] = pattern.split("*.");
    return origin.startsWith(scheme) && origin.slice(scheme.length).endsWith(`.${host}`);
  });
}

/** The page's values: from the address at once, and from the parent page's messages
 * once `allowed` (the embed's sites) is known. */
export function usePageContext(allowed: string[] | undefined): Record<string, unknown> {
  const [values, setValues] = useState<Record<string, unknown>>(fromAddress);
  useEffect(() => {
    if (!allowed) return;
    const listen = (event: MessageEvent) => {
      if (event.source !== window.parent || !originAllowed(event.origin, allowed)) return;
      const data = event.data as { type?: unknown; page?: unknown };
      if (data?.type !== MESSAGE_TYPE || typeof data.page !== "object" || data.page === null) return;
      setValues((current) => ({ ...current, ...(data.page as Record<string, unknown>) }));
    };
    window.addEventListener("message", listen);
    // Tells the page the frame is listening, so a script can post right away.
    if (window.parent !== window) window.parent.postMessage({ type: "aios-embed-ready" }, "*");
    return () => window.removeEventListener("message", listen);
  }, [allowed]);
  return values;
}
