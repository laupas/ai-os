import { ChevronDown } from "lucide-react";
import { createContext, type ReactNode, useContext, useEffect, useId, useRef, useState } from "react";
import { Card } from "@/components/ui/card";
import { useT } from "@/i18n/i18n";
import { collapsibleCardMessages } from "@/i18n/messages/collapsible-card";
import { cn } from "@/lib/utils";

// A card whose body folds away under its title. Whether it is open is kept per
// browser under `storageKey`, so a page looks the same on the next visit.

const PREFIX = "aios.collapsed.";

/** An order to the cards inside: open or close them all, or, with `key`, open that
 * one and scroll to it. Each new order needs a new `n`. */
export type CollapseCommand = { n: number; open: boolean; key?: string };
const CommandContext = createContext<CollapseCommand | null>(null);
export const CollapseCommands = CommandContext.Provider;

/** The element id of the card with this storage key, for links to it. */
export const collapsibleCardId = (key: string) => `card-${key.replace(/[^a-z0-9-]/gi, "-")}`;

function stored(key: string): boolean | null {
  try {
    const v = localStorage.getItem(PREFIX + key);
    return v === null ? null : v === "open";
  } catch {
    return null;
  }
}

function store(key: string, open: boolean) {
  try {
    localStorage.setItem(PREFIX + key, open ? "open" : "closed");
  } catch {
    // Private windows and blocked storage: it just opens as it did before.
  }
}

export function CollapsibleCard({
  title,
  summary,
  actions,
  storageKey,
  defaultOpen = false,
  forceOpen = false,
  className,
  children,
}: {
  title: ReactNode;
  /** Shown beside the title, open or not: what one needs to know without opening it. */
  summary?: ReactNode;
  /** Buttons at the right of the header, outside the toggle. */
  actions?: ReactNode;
  storageKey: string;
  defaultOpen?: boolean;
  /** Keeps it open whatever was chosen, e.g. while a form inside is in use. */
  forceOpen?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const t = useT(collapsibleCardMessages);
  const bodyId = useId();
  const [open, setOpen] = useState(() => stored(storageKey) ?? defaultOpen);
  const shown = open || forceOpen;
  const command = useContext(CommandContext);
  const handled = useRef(command?.n ?? 0);
  useEffect(() => {
    if (!command || command.n === handled.current) return;
    handled.current = command.n;
    if (command.key && command.key !== storageKey) return;
    setOpen(command.open);
    store(storageKey, command.open);
    if (command.key) requestAnimationFrame(() => document.getElementById(collapsibleCardId(storageKey))?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }, [command, storageKey]);
  const toggle = () => {
    const next = !shown;
    setOpen(next);
    store(storageKey, next);
  };
  return (
    <Card id={collapsibleCardId(storageKey)} className={cn("scroll-mt-16 p-4", className)}>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className="-m-1 flex min-w-0 flex-1 items-center gap-2 rounded-md p-1 text-left hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          aria-expanded={shown}
          aria-controls={bodyId}
          title={shown ? t("collapse") : t("expand")}
          onClick={toggle}
        >
          <ChevronDown className={cn("size-4 shrink-0 text-muted-foreground transition-transform", !shown && "-rotate-90")} />
          <span className="font-medium">{title}</span>
          {summary ? <span className="flex min-w-0 flex-wrap items-center gap-1.5">{summary}</span> : null}
        </button>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      {shown ? (
        <div id={bodyId} className="mt-3 space-y-4">
          {children}
        </div>
      ) : null}
    </Card>
  );
}
