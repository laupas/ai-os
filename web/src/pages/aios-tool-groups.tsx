import type { ReactNode } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { useT } from "@/i18n/i18n";
import { aiosToolGroupsMessages } from "@/i18n/messages/aios-tool-groups";

/** ai-os's own tools, by what ticking them lets an agent do. The names are ai-os's
 * own, so the list lives here; a tool not in it lands under "Other". The data tools
 * are every agent's: what they reach is set under Data access. */
const GROUPS: { id: "search" | "ask" | "send" | "goals" | "artifacts" | "code" | "images" | "logs" | "wait" | "config"; tools: string[] }[] = [
  { id: "search", tools: ["conversation_search"] },
  { id: "ask", tools: ["ask_human"] },
  { id: "send", tools: ["send_message", "send_webhook"] },
  { id: "goals", tools: ["goal_create", "goal_update", "goal_list", "goal_get"] },
  { id: "artifacts", tools: ["create_artifact", "create_spreadsheet"] },
  { id: "code", tools: ["run_python"] },
  { id: "images", tools: ["create_image"] },
  { id: "logs", tools: ["read_logs"] },
  { id: "wait", tools: ["wait"] },
  { id: "config", tools: ["config_list", "config_get", "config_put", "config_delete"] },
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
  const t = useT(aiosToolGroupsMessages);
  const known = new Set(GROUPS.flatMap((g) => g.tools));
  const other = tools.filter((t) => !known.has(t));
  const groups = [
    ...GROUPS.map((g) => ({ label: t(`${g.id}Label`), hint: t(`${g.id}Hint`), tools: g.tools.filter((x) => tools.includes(x)) })),
    ...(other.length ? [{ label: t("otherLabel"), hint: "", tools: other }] : []),
  ].filter((g) => g.tools.length);
  return (
    <div className="space-y-3">
      {groups.map((g) => {
        const on = g.tools.filter((x) => selected.includes(x)).length;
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
                {on && on < g.tools.length ? <span className="text-xs text-muted-foreground"> {t("someOf", { on, total: g.tools.length })}</span> : null}
                {g.hint ? <span className="block text-xs text-muted-foreground">{g.hint}</span> : null}
              </span>
            </label>
            <div className="mt-1 ml-6 grid gap-x-8 sm:grid-cols-2">{g.tools.map((x) => renderTool(x))}</div>
          </div>
        );
      })}
    </div>
  );
}
