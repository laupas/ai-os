import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Save, Trash2, Undo2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { BudgetList, BudgetName } from "@/components/budget-list";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { budgetsMessages } from "@/i18n/messages/budgets";
import { commonMessages } from "@/i18n/messages/common";
import {
  api,
  type AgentsData,
  type BudgetExtension,
  type BudgetLimit,
  type BudgetsData,
  type BudgetScope,
  type BudgetsSettings,
  type BudgetStatus,
  type Settings,
  type SettingsSections,
  type Trigger,
} from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { useUnsaved } from "@/lib/router";
import { when } from "@/lib/utils";

// Settings → Budgets: the limits are `budgets` in aios.yaml, saved like any other
// section (a commit, applied at once); the extensions and the state come from
// /api/budgets, where granting and revoking are audited.

const SCOPES: BudgetScope[] = ["user", "group", "agent", "trigger"];
const KEY: Record<BudgetScope, "users" | "groups" | "agents" | "triggers"> = {
  user: "users",
  group: "groups",
  agent: "agents",
  trigger: "triggers",
};

interface Row {
  scope: BudgetScope;
  target: string;
  day: string;
  month: string;
  perMember: boolean;
}

const amount = (text: string): number | null => (text.trim() === "" ? null : Number(text));
const valid = (text: string) => text.trim() === "" || (Number.isFinite(Number(text)) && Number(text) >= 0);

function rowsOf(saved: BudgetsSettings): Row[] {
  return SCOPES.flatMap((scope) =>
    Object.entries(saved[KEY[scope]] ?? {}).map(([target, limit]) => ({
      scope,
      target,
      day: limit.day == null ? "" : String(limit.day),
      month: limit.month == null ? "" : String(limit.month),
      perMember: Boolean(limit.per_member),
    })),
  );
}

export function BudgetsCard({ data }: { data: Settings }) {
  const sections = useQuery({ queryKey: ["settings-sections"], queryFn: () => api<SettingsSections>("GET", "/api/settings/sections") });
  const budgets = useQuery({ queryKey: ["budgets"], queryFn: () => api<BudgetsData>("GET", "/api/budgets") });
  const saved = (sections.data?.sections.budgets?.value ?? {}) as BudgetsSettings;
  if (!sections.data || !budgets.data) return null;
  return (
    <div className="max-w-4xl space-y-4">
      <Limits key={JSON.stringify(saved)} saved={saved} settings={data} />
      <Extensions budgets={budgets.data} />
      <Card className="p-4">
        <BudgetList data={budgets.data} bare />
      </Card>
    </div>
  );
}

function Limits({ saved, settings }: { saved: BudgetsSettings; settings: Settings }) {
  const t = useT(budgetsMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const agents = useQuery({ queryKey: ["agents"], queryFn: () => api<AgentsData>("GET", "/api/agents") });
  const triggers = useQuery({ queryKey: ["triggers"], queryFn: () => api<{ triggers: Trigger[] }>("GET", "/api/triggers") });
  const initial = rowsOf(saved);
  const [rows, setRows] = useState<Row[]>(initial);
  const [warnAt, setWarnAt] = useState(String(Math.round((saved.warn_at ?? 0.8) * 100)));
  const [reserve, setReserve] = useState(String(saved.reserve_usd ?? 0.05));
  const set = (index: number, change: Partial<Row>) => setRows((all) => all.map((r, i) => (i === index ? { ...r, ...change } : r)));
  // What a limit can be for, as { id saved in aios.yaml, name people know }.
  const choices: Record<BudgetScope, { id: string; name: string }[]> = {
    user: settings.users.map((u) => ({ id: u.id, name: u.name || u.id })),
    group: settings.groups.map((g) => ({ id: g.id, name: g.name || g.id })),
    agent: (agents.data?.agents ?? []).map((a) => ({ id: a.name, name: a.name })),
    trigger: (triggers.data?.triggers ?? []).map((tr) => ({ id: tr.name, name: tr.name })),
  };
  // A limit saved for something that no longer exists keeps its id, so it can be seen and removed.
  const choicesFor = (row: Row) =>
    row.target && !choices[row.scope].some((c) => c.id === row.target)
      ? [...choices[row.scope], { id: row.target, name: row.target }]
      : choices[row.scope];

  const seen = new Set<string>();
  const problems = rows.filter((r) => {
    const key = `${r.scope}:${r.target.trim()}`;
    const bad = !r.target.trim() || seen.has(key) || !valid(r.day) || !valid(r.month) || (amount(r.day) === null && amount(r.month) === null);
    seen.add(key);
    return bad;
  });
  const warn = Number(warnAt);
  const badWarn = !(Number.isFinite(warn) && warn > 0 && warn <= 100);
  const badReserve = !valid(reserve) || reserve.trim() === "";

  const value: BudgetsSettings = { ...saved, warn_at: warn / 100, reserve_usd: Number(reserve) };
  for (const scope of SCOPES) {
    const limits: Record<string, BudgetLimit> = {};
    for (const r of rows.filter((x) => x.scope === scope)) {
      const limit: BudgetLimit = {};
      if (amount(r.day) !== null) limit.day = amount(r.day);
      if (amount(r.month) !== null) limit.month = amount(r.month);
      if (scope === "group" && r.perMember) limit.per_member = true;
      limits[r.target.trim()] = limit;
    }
    if (Object.keys(limits).length) value[KEY[scope]] = limits;
    else delete value[KEY[scope]];
  }
  const dirty =
    JSON.stringify(rows) !== JSON.stringify(initial) ||
    warnAt !== String(Math.round((saved.warn_at ?? 0.8) * 100)) ||
    reserve !== String(saved.reserve_usd ?? 0.05);
  useUnsaved(dirty);
  const invalid = problems.length > 0 || badWarn || badReserve;

  const save = useMutation({
    mutationFn: () => api("PUT", "/api/settings/sections/budgets", { value }),
    onSuccess: () => {
      toast.success(t("saved"));
      void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      void queryClient.invalidateQueries({ queryKey: ["budgets"] });
    },
    onError: (e) => toast.error(e.message),
  });

  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-0 flex-1">
          <div className="font-medium">{t("title")}</div>
          <p className="text-sm text-muted-foreground">{t("description")}</p>
        </div>
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || invalid || save.isPending}>
          <Save /> {common("save")}
        </Button>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1">
          <Label htmlFor="budget-warn">{t("warnAt")}</Label>
          <Input id="budget-warn" inputMode="numeric" value={warnAt} onChange={(e) => setWarnAt(e.target.value)} aria-invalid={badWarn} />
          <Hint>{t("warnAtHint")}</Hint>
        </div>
        <div className="space-y-1">
          <Label htmlFor="budget-reserve">{t("reserve")}</Label>
          <Input id="budget-reserve" inputMode="decimal" value={reserve} onChange={(e) => setReserve(e.target.value)} aria-invalid={badReserve} />
          <Hint>{t("reserveHint")}</Hint>
        </div>
      </div>
      <div className="space-y-2">
        <div className="text-sm font-medium">{t("limits")}</div>
        <p className="text-xs text-muted-foreground">{t("limitsHint")}</p>
        <div className="divide-y rounded-lg border">
          {rows.map((row, index) => (
            <div key={index} className="flex flex-wrap items-center gap-2 p-2">
              <NativeSelect
                aria-label={t("scope")}
                className="w-32"
                value={row.scope}
                onChange={(e) => set(index, { scope: e.target.value as BudgetScope, target: "", perMember: false })}
              >
                {SCOPES.map((s) => (
                  <option key={s} value={s}>
                    {t(`scope_${s}`)}
                  </option>
                ))}
              </NativeSelect>
              <NativeSelect
                aria-label={t("target")}
                className="w-40 flex-1"
                value={row.target}
                aria-invalid={!row.target}
                onChange={(e) => set(index, { target: e.target.value })}
              >
                <option value="" disabled>
                  {t("target")}
                </option>
                {choicesFor(row).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </NativeSelect>
              <Input
                aria-label={t("perDay")}
                placeholder={t("perDay")}
                className="w-32"
                inputMode="decimal"
                value={row.day}
                aria-invalid={!valid(row.day)}
                onChange={(e) => set(index, { day: e.target.value })}
              />
              <Input
                aria-label={t("perMonth")}
                placeholder={t("perMonth")}
                className="w-32"
                inputMode="decimal"
                value={row.month}
                aria-invalid={!valid(row.month)}
                onChange={(e) => set(index, { month: e.target.value })}
              />
              {row.scope === "group" ? (
                <label className="flex items-center gap-2 text-xs">
                  <Switch checked={row.perMember} onCheckedChange={(perMember) => set(index, { perMember })} />
                  {t("perMember")}
                </label>
              ) : null}
              <Button variant="ghost" size="icon" aria-label={t("remove")} onClick={() => setRows((all) => all.filter((_, i) => i !== index))}>
                <Trash2 />
              </Button>
            </div>
          ))}
          <div className="p-2">
            <Button variant="outline" size="sm" onClick={() => setRows((all) => [...all, { scope: "user", target: "", day: "", month: "", perMember: false }])}>
              <Plus /> {t("addLimit")}
            </Button>
          </div>
        </div>
        {problems.length ? <p className="text-xs text-destructive">{t("invalid")}</p> : null}
      </div>
    </Card>
  );
}

/** What can be extended: each budget and period as it stands now. */
const choiceOf = (s: BudgetStatus) => JSON.stringify([s.scope, s.target, s.period, s.user_id]);

function Extensions({ budgets }: { budgets: BudgetsData }) {
  const t = useT(budgetsMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [choice, setChoice] = useState("");
  const [usd, setUsd] = useState("");
  const [reason, setReason] = useState("");
  const chosen = budgets.budgets.find((s) => choiceOf(s) === choice) ?? budgets.budgets[0];
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["budgets"] });
  const grant = useMutation({
    mutationFn: () =>
      api<BudgetExtension>("POST", "/api/budgets/extensions", {
        scope: chosen.scope,
        target: chosen.target,
        period: chosen.period,
        user_id: chosen.user_id,
        amount_usd: Number(usd),
        reason: reason.trim(),
      }),
    onSuccess: () => {
      toast.success(t("granted"));
      setUsd("");
      setReason("");
      refresh();
    },
    onError: (e) => toast.error(e.message),
  });
  const revoke = async (extension: BudgetExtension) => {
    if (!(await confirm({ title: t("revokeTitle"), body: t("revokeBody"), action: t("revoke"), destructive: true }))) return;
    try {
      await api("DELETE", `/api/budgets/extensions/${extension.id}`);
      toast.success(t("revoked"));
      refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const statusOf = (e: BudgetExtension) =>
    budgets.budgets.find((s) => s.scope === e.scope && s.target === e.target && s.period === e.period && s.user_id === e.user_id);
  const amountOk = Number.isFinite(Number(usd)) && Number(usd) > 0;
  return (
    <Card className="space-y-3 p-4">
      <div>
        <div className="font-medium">{t("extensions")}</div>
        <p className="text-sm text-muted-foreground">{t("extensionsHint")}</p>
      </div>
      {(budgets.extensions ?? []).length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("noExtensions")}</p>
      ) : (
        <div className="divide-y rounded-lg border">
          {(budgets.extensions ?? []).map((e) => {
            const status = statusOf(e);
            return (
              <div key={e.id} className="flex flex-wrap items-center gap-2 p-2 text-sm">
                <div className="min-w-0 flex-1">
                  <div className="truncate">
                    {status ? <BudgetName status={status} /> : `${t(`scope_${e.scope}`)} ${e.target_name || e.target}`} · {t(e.period)}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {t("grantedBy", { amount: `$${e.amount_usd.toFixed(2)}`, who: e.granted_by_name || e.granted_by, when: when(e.at), reason: e.reason })}
                  </div>
                </div>
                <Button variant="ghost" size="sm" onClick={() => void revoke(e)}>
                  <Undo2 /> {t("revoke")}
                </Button>
              </div>
            );
          })}
        </div>
      )}
      {budgets.budgets.length === 0 ? (
        <p className="text-xs text-muted-foreground">{t("nothingToExtend")}</p>
      ) : (
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-48 flex-1 space-y-1">
            <Label htmlFor="extension-budget">{t("budget")}</Label>
            <NativeSelect id="extension-budget" value={chosen ? choiceOf(chosen) : ""} onChange={(e) => setChoice(e.target.value)}>
              {budgets.budgets.map((s) => (
                <option key={choiceOf(s)} value={choiceOf(s)}>
                  {t(`scope_${s.scope}`)} {s.target_name || s.target}
                  {s.user_id ? ` (${t("perMember")}, ${s.user_name || s.user_id})` : ""} · {t(s.period)}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="w-32 space-y-1">
            <Label htmlFor="extension-amount">{t("amount")}</Label>
            <Input id="extension-amount" inputMode="decimal" value={usd} onChange={(e) => setUsd(e.target.value)} />
          </div>
          <div className="min-w-48 flex-1 space-y-1">
            <Label htmlFor="extension-reason">{t("reason")}</Label>
            <Input id="extension-reason" value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
          <Button onClick={() => grant.mutate()} disabled={!chosen || !amountOk || !reason.trim() || grant.isPending}>
            <Plus /> {t("grant")}
          </Button>
        </div>
      )}
    </Card>
  );
}
