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

/** The page's values: from the address at once, and from the parent page's messages.
 *
 * Only the parent page is listened to. Which pages may be that parent is the server's
 * `frame-ancestors` (the embed's `allowed_origins`, checked by the browser for every
 * ancestor), so the frame needs no list of its own: the list is not public. */
export function usePageContext(): Record<string, unknown> {
  const [values, setValues] = useState<Record<string, unknown>>(fromAddress);
  useEffect(() => {
    if (window.parent === window) return;
    const listen = (event: MessageEvent) => {
      if (event.source !== window.parent) return;
      const data = event.data as { type?: unknown; page?: unknown };
      if (data?.type !== MESSAGE_TYPE || typeof data.page !== "object" || data.page === null) return;
      setValues((current) => ({ ...current, ...(data.page as Record<string, unknown>) }));
    };
    window.addEventListener("message", listen);
    // Tells the page the frame is listening, so a script can post right away.
    window.parent.postMessage({ type: "aios-embed-ready" }, "*");
    return () => window.removeEventListener("message", listen);
  }, []);
  return values;
}
