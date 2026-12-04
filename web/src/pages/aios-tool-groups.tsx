import type { ReactNode } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import type { DataReachRow } from "@/lib/api";

/** ai-os's own tools, by what ticking them lets an agent do. The names are ai-os's
 * own, so the list lives here; a tool not in it lands under "Other". */
const GROUPS: { label: string; hint: string; tools: string[]; reach?: "read" | "write" }[] = [
  {
    label: "Read ai-os data",
    hint: "Look up and read documents in the collections below. Of memories and conversations only the current user's and the shared ones.",
    tools: ["data_list_collections", "data_query", "data_get"],
    reach: "read",
  },
  {
    label: "Write ai-os data",
    hint: "Save and delete documents. One tool for every writable collection below: granting it for memories also reaches the others.",
    tools: ["data_put", "data_delete"],
    reach: "write",
  },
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

const APPROVAL: Record<string, (approver: string) => string> = {
  none: () => "no approval",
  shared: (p) => `own: no approval · shared: approved by ${p}`,
  always: (p) => `every write approved by ${p}`,
};

export function AiosToolGroups({
  tools,
  selected,
  onChange,
  reach,
  renderTool,
}: {
  tools: string[];
  selected: string[];
  onChange: (tools: string[], on: boolean) => void;
  reach: DataReachRow[];
  /** The row for one tool: its checkbox and approval setting. */
  renderTool: (tool: string) => ReactNode;
}) {
  const known = new Set(GROUPS.flatMap((g) => g.tools));
  const other = tools.filter((t) => !known.has(t));
  const groups = [
    ...GROUPS.map((g) => ({ ...g, tools: g.tools.filter((t) => tools.includes(t)) })),
    ...(other.length ? [{ label: "Other", hint: "", tools: other, reach: undefined }] : []),
  ].filter((g) => g.tools.length);
  return (
    <div className="space-y-3">
      {groups.map((g) => {
        const on = g.tools.filter((t) => selected.includes(t)).length;
        const rows = g.reach ? reach.filter((r) => (g.reach === "write" ? r.write : true)) : [];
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
            {rows.length ? (
              <ul className="mt-1 ml-6 space-y-0.5 text-xs text-muted-foreground">
                {rows.map((r) => (
                  <li key={r.collection}>
                    <code>{r.collection}</code>
                    {g.reach === "read" ? (r.owned ? ": own and shared" : "") : r.approval ? `: ${APPROVAL[r.approval]?.(r.approver ?? "") ?? r.approval}` : ""}
                  </li>
                ))}
              </ul>
            ) : null}
            <div className="mt-1 ml-6 grid gap-x-8 sm:grid-cols-2">{g.tools.map((t) => renderTool(t))}</div>
          </div>
        );
      })}
    </div>
  );
}
