import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, RefreshCw } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { mcpToolPickerMessages } from "@/i18n/messages/mcp-tool-picker";
import { settingsSectionsMessages } from "@/i18n/messages/settings-sections";
import { api, type Connector } from "@/lib/api";

export type McpTools = Record<string, string[]>;

/** A group's MCP tools (`mcp_tools`): per connector, none, all ("*") or a chosen few.
 * ai-os's own tools are never offered; `ask` covers them. */
export function McpToolPicker({ value, onChange, active = true }: { value: McpTools; onChange: (next: McpTools) => void; active?: boolean }) {
  const t = useT(mcpToolPickerMessages);
  const { data } = useQuery({ queryKey: ["connectors"], queryFn: () => api<{ connectors: Connector[] }>("GET", "/api/connectors") });
  const connectors = (data?.connectors ?? []).filter((c) => !c.builtin);
  const set = (name: string, tools: string[] | null) => {
    const next = { ...value };
    if (tools === null) delete next[name];
    else next[name] = tools;
    onChange(next);
  };
  return (
    <div className="space-y-2">
      <div className="text-sm font-medium">{t("title")}</div>
      {!active ? <p className="rounded-md border border-warning/40 bg-warning/10 p-2 text-xs">{t("inactive")}</p> : null}
      <div className={active ? "space-y-2" : "space-y-2 opacity-50"}>
      <ToolLookup connectors={connectors} />
      {data && connectors.length === 0 ? <p className="text-xs text-muted-foreground">{t("none")}</p> : null}
      {connectors.map((c) => {
        const tools = value[c.id];
        const on = tools !== undefined;
        const all = on && tools.includes("*");
        return (
          <div key={c.id} className="rounded-md border px-2 py-1">
            <div className="flex flex-wrap items-center gap-2">
              <CheckRow label={<code>{c.id}</code>} checked={on} onChange={(v) => set(c.id, v ? ["*"] : null)} />
              {!c.enabled ? <Badge variant="secondary">{t("off")}</Badge> : null}
            </div>
            {on ? (
              <div className="space-y-1 pb-1 pl-6">
                <CheckRow label={t("all")} checked={all} onChange={(v) => set(c.id, v ? ["*"] : [])} />
                {!all ? (
                  c.tools.length === 0 ? (
                    <p className="text-xs text-muted-foreground">{t("noTools")}</p>
                  ) : (
                    c.tools.map((tool) => (
                      <CheckRow
                        key={tool}
                        label={<code className="text-xs">{tool}</code>}
                        checked={tools.includes(tool)}
                        onChange={(v) => set(c.id, v ? [...tools, tool].sort() : tools.filter((x) => x !== tool))}
                      />
                    ))
                  )
                ) : null}
              </div>
            ) : null}
          </div>
        );
      })}
      </div>
      <Hint>{t("hint")}</Hint>
    </div>
  );
}

/** Starts the connectors whose tools are not known yet (or all of them, to refresh),
 * as on the Permissions page, so their tools can be picked here. */
function ToolLookup({ connectors }: { connectors: Connector[] }) {
  const queryClient = useQueryClient();
  const t = useT(settingsSectionsMessages);
  const [running, setRunning] = useState<string[]>([]);
  const enabled = connectors.filter((c) => c.enabled);
  const unknown = enabled.filter((c) => !c.tools.length);
  const targets = unknown.length ? unknown : enabled;
  if (!enabled.length) return null;
  const look = async () => {
    setRunning(targets.map((c) => c.id));
    const results = await Promise.allSettled(
      targets.map(async (c) => {
        try {
          const r = await api<{ status: string; error: string | null }>("POST", `/api/connectors/${encodeURIComponent(c.id)}/start`);
          if (r.status !== "connected") throw new Error(`${c.id}: ${r.error ?? r.status}`);
        } finally {
          setRunning((left) => left.filter((n) => n !== c.id));
        }
      }),
    );
    void queryClient.invalidateQueries({ queryKey: ["connectors"] });
    const failed = results.flatMap((r) => (r.status === "rejected" ? [(r.reason as Error).message] : []));
    if (failed.length) toast.error(t("notStarted", { list: failed.join("; ") }));
    else toast.success(t("toolsLookedUp"));
  };
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-md border bg-muted/30 p-2">
      <p className="min-w-0 flex-1 text-xs text-muted-foreground">
        {running.length
          ? t("starting", { names: running.join(", ") })
          : unknown.length
            ? t("toolsUnknown", { names: unknown.map((c) => c.id).join(", ") })
            : t("allKnown")}
      </p>
      <Button type="button" size="sm" variant="outline" onClick={() => void look()} disabled={running.length > 0}>
        {running.length ? <Loader2 className="animate-spin" /> : <RefreshCw />} {unknown.length ? t("lookUp") : t("refreshTools")}
      </Button>
    </div>
  );
}
