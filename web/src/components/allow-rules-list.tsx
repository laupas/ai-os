import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useT } from "@/i18n/i18n";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { api, type AllowRule } from "@/lib/api";
import { when } from "@/lib/utils";

/** The standing rules ("allow from now on"): all of them, one agent's, or those
 * the caller made or that skip their own questions. Each says how far it reaches,
 * whose calls it covers, who made it, until when, and whether it applies now; its
 * author, the person it covers or an administrator removes it. */
export function AllowRulesList({
  filter,
  description,
  hideWhenEmpty = false,
}: {
  /** `""` for all (administrators), `agent=<name>`, or `mine=1`. */
  filter: string;
  description: string;
  hideWhenEmpty?: boolean;
}) {
  const t = useT(approvalRulesMessages);
  const queryClient = useQueryClient();
  const key = ["allow-rules", filter];
  const { data } = useQuery({
    queryKey: key,
    queryFn: () => api<{ rules: AllowRule[] }>("GET", `/api/allow-rules${filter ? `?${filter}` : ""}`),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api("DELETE", `/api/allow-rules/${encodeURIComponent(id)}`),
    onSuccess: () => {
      toast.success(t("removed"));
      return queryClient.invalidateQueries({ queryKey: ["allow-rules"] });
    },
    onError: (e) => toast.error(e.message),
  });
  if (!data || (hideWhenEmpty && !data.rules.length)) return null;
  const reach = (r: AllowRule) =>
    r.scope === "exact"
      ? t("scopeExactShort")
      : r.scope === "pattern"
        ? t("scopePatternShort", { keys: Object.keys(r.arguments).sort().join(", ") })
        : t("scopeToolShort");
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("rulesTitle")}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {!data.rules.length ? <p className="text-sm text-muted-foreground">{t("rulesEmpty")}</p> : null}
        {data.rules.map((r) => (
          <div key={r.id} className="flex flex-wrap items-start justify-between gap-2 rounded-lg border p-3 text-sm">
            <div className="min-w-0 space-y-1">
              <div className="font-medium">
                <code>{r.tool_name}</code> · {r.agent ?? t("directCalls")} · {reach(r)} ·{" "}
                {r.reach === "person"
                  ? t("reachPerson", { name: r.owner_name || r.owner_id || "?" })
                  : r.reach === "team"
                    ? t("reachTeam", { name: r.team_name ?? r.team_id ?? "?" })
                    : t("reachEveryone")}
              </div>
              <div className="text-xs text-muted-foreground">
                {t("by", { name: r.author_name })}{" "}
                · {when(r.created_at)} · {r.expires_at ? t("until", { date: when(r.expires_at) }) : t("forever")}
              </div>
              {r.inactive ? <Badge variant="outline">{t("inactive", { reason: r.inactive })}</Badge> : null}
            </div>
            {r.removable ? (
              <Button size="sm" variant="outline" disabled={remove.isPending} onClick={() => remove.mutate(r.id)}>
                {t("remove")}
              </Button>
            ) : null}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
