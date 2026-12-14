import { Braces, ChevronDown, ChevronRight } from "lucide-react";
import { useRef, useState } from "react";
import { Input, Textarea } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { workflowsDataFieldMessages } from "@/i18n/messages/workflows-data-field";
import { cn } from "@/lib/utils";
import type { DataNode } from "./data-paths";

function Branch({ node, onPick, depth }: { node: DataNode; onPick: (path: string) => void; depth: number }) {
  const t = useT(workflowsDataFieldMessages);
  const [open, setOpen] = useState(depth === 0);
  const inner = node.children.length > 0;
  return (
    <li>
      <div className="flex items-center gap-1" style={{ paddingLeft: depth * 12 }}>
        {inner ? (
          <button type="button" className="text-muted-foreground" onClick={() => setOpen(!open)} aria-label={open ? t("collapse") : t("expand")}>
            {open ? <ChevronDown className="size-3" /> : <ChevronRight className="size-3" />}
          </button>
        ) : (
          <span className="w-3" />
        )}
        <button type="button" className="min-w-0 flex-1 truncate rounded px-1 py-0.5 text-left hover:bg-muted" onClick={() => onPick(node.path)} title={node.path}>
          <span className="font-mono">{node.label}</span>
          {node.preview !== undefined ? <span className="ml-2 text-muted-foreground">{node.preview}</span> : null}
        </button>
      </div>
      {inner && open ? (
        <ul>
          {node.children.map((c) => (
            <Branch key={c.path} node={c} onPick={onPick} depth={depth + 1} />
          ))}
        </ul>
      ) : null}
    </li>
  );
}

/** A button that opens the data a template can use, as a tree with the example
 * values; a click hands on the value's path. */
export function DataButton({ nodes, onPick, className }: { nodes: DataNode[]; onPick: (path: string) => void; className?: string }) {
  const t = useT(workflowsDataFieldMessages);
  const [open, setOpen] = useState(false);
  return (
    <div className={cn("relative", className)}>
      <button
        type="button"
        className="flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] text-muted-foreground hover:bg-muted hover:text-foreground"
        onClick={() => setOpen(!open)}
        title={t("insertTitle")}
      >
        <Braces className="size-3" /> {t("data")}
      </button>
      {open ? (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute right-0 z-50 mt-1 max-h-80 w-80 overflow-auto rounded-md border bg-popover p-2 text-xs text-popover-foreground shadow-lg">
            <p className="mb-1 text-muted-foreground">{t("pickHint")}</p>
            <ul>
              {nodes.map((n) => (
                <Branch
                  key={n.path}
                  node={n}
                  depth={0}
                  onPick={(path) => {
                    onPick(path);
                    setOpen(false);
                  }}
                />
              ))}
            </ul>
          </div>
        </>
      ) : null}
    </div>
  );
}

/** A text field for a template, with a button to insert data at the cursor as
 * `{{ path }}` (as `path` alone for an expression). */
export function TemplateField({
  value,
  onChange,
  nodes,
  multiline,
  rows = 4,
  placeholder,
  expression,
  className,
}: {
  value: string;
  onChange: (value: string) => void;
  nodes: DataNode[];
  multiline?: boolean;
  rows?: number;
  placeholder?: string;
  /** An expression (a condition, a list): paths go in without `{{ }}`. */
  expression?: boolean;
  className?: string;
}) {
  const field = useRef<HTMLInputElement & HTMLTextAreaElement>(null);
  const insert = (path: string) => {
    const text = expression ? path : `{{ ${path} }}`;
    const el = field.current;
    const at = el?.selectionStart ?? value.length;
    const end = el?.selectionEnd ?? at;
    const next = expression && !value.trim() ? text : value.slice(0, at) + text + value.slice(end);
    onChange(next);
    requestAnimationFrame(() => {
      el?.focus();
      const cursor = expression && !value.trim() ? text.length : at + text.length;
      el?.setSelectionRange(cursor, cursor);
    });
  };
  return (
    <div className="relative">
      {multiline ? (
        <Textarea ref={field} rows={rows} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className={cn("pr-16", className)} />
      ) : (
        <Input ref={field} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className={cn("pr-16", className)} />
      )}
      <DataButton nodes={nodes} onPick={insert} className="absolute top-1.5 right-1.5" />
    </div>
  );
}
