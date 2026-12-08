import type { ReactNode } from "react";
import { Checkbox } from "@/components/ui/checkbox";

/** ai-os's own tools, by what ticking them lets an agent do. The names are ai-os's
 * own, so the list lives here; a tool not in it lands under "Other". The data tools
 * are every agent's: what they reach is set under Data access. */
const GROUPS: { label: string; hint: string; tools: string[] }[] = [
  { label: "Search conversations", hint: "Search the current user's earlier conversations.", tools: ["conversation_search"] },
  { label: "Ask the user", hint: "Put a question with choices to the user and wait for the answer.", tools: ["ask_human"] },
  { label: "Send messages", hint: "Message people on a channel, or call a webhook. May ask for approval first.", tools: ["send_message", "send_webhook"] },
  { label: "Create artifacts", hint: "Make a file or page the user can open.", tools: ["create_artifact"] },
  { label: "Read logs", hint: "Read ai-os's own log.", tools: ["read_logs"] },
  {
    label: "Change configuration",
    hint: "List and read agents, skills, triggers and the like; a change always asks an administrator.",
    tools: ["config_list", "config_get", "config_put", "config_delete"],
  },
];

export function AiosToolGroups({
  tools,
  selected,
  onChange,
  renderTool,
}: {
  tools: string[];
  selected: string[];
  onChange: (tools: string[], on: boolean) => void;
  /** The row for one tool: its checkbox and approval setting. */
  renderTool: (tool: string) => ReactNode;
}) {
  const known = new Set(GROUPS.flatMap((g) => g.tools));
  const other = tools.filter((t) => !known.has(t));
  const groups = [
    ...GROUPS.map((g) => ({ ...g, tools: g.tools.filter((t) => tools.includes(t)) })),
    ...(other.length ? [{ label: "Other", hint: "", tools: other }] : []),
  ].filter((g) => g.tools.length);
  return (
    <div className="space-y-3">
      {groups.map((g) => {
        const on = g.tools.filter((t) => selected.includes(t)).length;
        return (
          <div key={g.label} className="rounded-md border p-2">
            <label className="flex cursor-pointer items-start gap-2 text-sm">
              <Checkbox
                className="mt-0.5"
                checked={on === g.tools.length ? true : on ? "indeterminate" : false}
                onCheckedChange={(v) => onChange(g.tools, v === true)}
              />
              <span className="min-w-0">
                <span className="font-medium">{g.label}</span>
                {on && on < g.tools.length ? <span className="text-xs text-muted-foreground"> ({on} of {g.tools.length})</span> : null}
                {g.hint ? <span className="block text-xs text-muted-foreground">{g.hint}</span> : null}
              </span>
            </label>
            <div className="mt-1 ml-6 grid gap-x-8 sm:grid-cols-2">{g.tools.map((t) => renderTool(t))}</div>
          </div>
        );
      })}
    </div>
  );
}
