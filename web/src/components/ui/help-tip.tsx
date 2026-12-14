import { CircleHelp } from "lucide-react";
import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useT } from "@/i18n/i18n";
import { uiHelpTipMessages } from "@/i18n/messages/ui-help-tip";
import { cn } from "@/lib/utils";

const WIDTH = 380;
const GAP = 6;
const MARGIN = 8;

/** A small "?" that opens a short explanation beside it, so a page can say more
 * without spending space on it. Opens on click or tap, closes on a click
 * elsewhere, Escape or a second click. */
export function HelpTip({ children, label, className }: { children: ReactNode; label?: string; className?: string }) {
  const t = useT(uiHelpTipMessages);
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState<{ top: number; left: number; width: number } | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const id = useId();

  useLayoutEffect(() => {
    if (!open || !button.current) return;
    const place = () => {
      const r = button.current!.getBoundingClientRect();
      const width = Math.min(WIDTH, window.innerWidth - 2 * MARGIN);
      const left = Math.max(MARGIN, Math.min(r.left, window.innerWidth - width - MARGIN));
      const height = panel.current?.offsetHeight ?? 0;
      const below = r.bottom + GAP;
      const above = r.top - GAP - height;
      const fitsBelow = below + height <= window.innerHeight - MARGIN;
      const top = fitsBelow ? below : above >= MARGIN ? above : Math.max(MARGIN, window.innerHeight - height - MARGIN);
      setAt({ top, left, width });
    };
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => {
      const t = e.target as Node;
      if (!button.current?.contains(t) && !panel.current?.contains(t)) setOpen(false);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        button.current?.focus();
      }
    };
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  return (
    <>
      <button
        ref={button}
        type="button"
        aria-label={label ?? t("help")}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        className={cn(
          "inline-flex size-4 shrink-0 items-center justify-center rounded-full align-middle text-muted-foreground outline-none hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 pointer-coarse:size-6",
          open && "text-foreground",
          className,
        )}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((o) => !o);
        }}
      >
        <CircleHelp className="size-3.5" />
      </button>
      {open
        ? createPortal(
            <div
              ref={panel}
              id={id}
              role="note"
              className="fixed z-50 max-h-[70vh] space-y-1.5 overflow-y-auto rounded-md border bg-popover px-3 py-2 text-xs leading-relaxed font-normal text-popover-foreground shadow-md [&_code]:rounded [&_code]:bg-muted [&_code]:px-1"
              style={{ top: at?.top ?? -9999, left: at?.left ?? 0, width: at?.width ?? WIDTH, visibility: at ? "visible" : "hidden" }}
            >
              {children}
            </div>,
            document.body,
          )
        : null}
    </>
  );
}
