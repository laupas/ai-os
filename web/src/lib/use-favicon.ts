import { useEffect } from "react";

/** Shows `href` as the tab's icon while the calling page is open, and the console's
 * own icon again when it closes. */
export function useFavicon(href: string) {
  useEffect(() => {
    const link = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    if (!link) return;
    const previous = link.href;
    link.href = href;
    return () => {
      link.href = previous;
    };
  }, [href]);
}
