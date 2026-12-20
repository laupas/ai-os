import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { CheckRow } from "@/components/ui/checkbox";
import { NativeSelect } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { api, type AllowRequest, type AllowScope, type Approval, type ApprovalChoices, type ReachOption } from "@/lib/api";

const DAYS = [1, 7, 30, 90, 0];

/** "Allow from now on" on an approval card: the approver picks how far (this exact
 * call, the same values for some arguments, or the tool for its agent), for whom
 * (the person asked for, a team, everyone, as far as their own right reaches) and
 * for how long, then answers Yes with it. Shown only where the approval offers it:
 * never for what ai-os always asks. */
export function AllowFromNowOn({
  id,
  choices,
  reaches: given,
  onAllow,
}: {
  /** The approval, to ask whose calls the viewer may let it cover when `reaches`
   * is not given (a chat's card: the conversation's events are not per viewer). */
  id: string;
  choices: ApprovalChoices;
  /** Whose calls the viewer may let it cover; none: the person asked for. */
  reaches?: ReachOption[];
  onAllow: (allow: AllowRequest) => Promise<void>;
}) {
  const t = useT(approvalRulesMessages);
  const offered = (choices.allow ?? []).map((o) => o.scope);
  const [open, setOpen] = useState(false);
  const [scope, setScope] = useState<AllowScope>(offered[0] ?? "exact");
  const [keys, setKeys] = useState<string[]>([]);
  const [days, setDays] = useState(30);
  const [whom, setWhom] = useState(0);
  const [busy, setBusy] = useState(false);
  const { data: listed } = useQuery({
    queryKey: ["approvals"],
    queryFn: () => api<{ approvals: Approval[] }>("GET", "/api/approvals"),
    enabled: open && given === undefined,
  });
  const reaches = given ?? listed?.approvals.find((a) => a.id === id)?.reaches ?? [];
  if (!offered.length) return null;
  if (!open) {
    return (
      <Button size="sm" variant="ghost" onClick={() => setOpen(true)}>
        {t("allowOpen")}
      </Button>
    );
  }
  const tool = choices.tool ?? "";
  const patternKeys = choices.arguments ?? [];
  const label = (s: AllowScope) =>
    s === "exact"
      ? t("scopeExact")
      : s === "pattern"
        ? t("scopePattern", { tool })
        : choices.agent
          ? t("scopeToolAgent", { tool, agent: choices.agent })
          : t("scopeToolDirect", { tool });
  const missing = scope === "pattern" && !keys.length;
  const confirm = async () => {
    setBusy(true);
    try {
      const reach = reaches[whom];
      await onAllow({
        scope,
        days,
        ...(scope === "pattern" ? { keys } : {}),
        ...(reach ? { reach: reach.reach, ...(reach.team_id ? { team_id: reach.team_id } : {}) } : {}),
      });
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mt-2 w-full space-y-2 rounded-lg border bg-background/60 p-3 text-sm">
      <div className="font-medium">{t("allowTitle")}</div>
      {offered.map((s) => (
          <div key={s}>
            <label className="flex cursor-pointer items-center gap-2">
              <input type="radio" name="scope" checked={scope === s} onChange={() => setScope(s)} />
              <span>{label(s)}</span>
            </label>
            {s === "pattern" && scope === "pattern" ? (
              <div className="ml-6 flex flex-wrap gap-x-4">
                {patternKeys.map((k) => (
                  <CheckRow
                    key={k}
                    label={<code>{k}</code>}
                    checked={keys.includes(k)}
                    onChange={(on) => setKeys(on ? [...keys, k] : keys.filter((x) => x !== k))}
                  />
                ))}
              </div>
            ) : null}
          </div>
      ))}
      {reaches.length > 1 ? (
        <label className="flex items-center gap-2">
          {t("reachTitle")}
          <NativeSelect className="w-auto" value={whom} onChange={(e) => setWhom(Number(e.target.value))}>
            {reaches.map((r, i) => (
              <option key={`${r.reach}-${r.team_id ?? ""}`} value={i}>
                {r.reach === "person"
                  ? t("reachPerson", { name: r.name })
                  : r.reach === "team"
                    ? t("reachTeam", { name: r.name })
                    : t("reachEveryone")}
              </option>
            ))}
          </NativeSelect>
        </label>
      ) : null}
      <label className="flex items-center gap-2">
        {t("duration")}
        <NativeSelect className="w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))}>
          {DAYS.map((d) => (
            <option key={d} value={d}>
              {d ? t("days", { count: d }) : t("noEnd")}
            </option>
          ))}
        </NativeSelect>
      </label>
      {missing ? <p className="text-xs text-muted-foreground">{t("pickArgument")}</p> : null}
      <div className="flex gap-2">
        <Button size="sm" disabled={busy || missing} onClick={confirm}>
          {t("confirm")}
        </Button>
        <Button size="sm" variant="outline" onClick={() => setOpen(false)}>
          {t("cancel")}
        </Button>
      </div>
    </div>
  );
}
