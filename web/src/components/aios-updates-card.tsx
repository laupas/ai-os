import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Loader2, RefreshCw, Save } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { formatSchedule, parseSchedule, ScheduleFields } from "@/components/store-updates-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Hint, Input, Label } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { aiosUpdatesCardMessages } from "@/i18n/messages/aios-updates-card";
import { commonMessages } from "@/i18n/messages/common";
import { api, type AiosUpdatesSettings, type AiosUpdatesStatus, type SettingsSections } from "@/lib/api";
import { useUnsaved } from "@/lib/router";
import { when } from "@/lib/utils";

// The check for a newer ai-os: `aios_updates` in aios.yaml, saved like any other
// section (a commit, applied at once), plus its state from /api/aios/updates.

const DEFAULTS = { enabled: true, cron: ["0 6 * * 1"], repo: "laupas/ai-os", hint: "" };

/** What the last check found, for an administrator; refetched now and then so the sidebar notices. */
export const useAiosUpdates = (enabled = true) =>
  useQuery({
    queryKey: ["aios-updates"],
    queryFn: () => api<AiosUpdatesStatus>("GET", "/api/aios/updates"),
    enabled,
    staleTime: 10 * 60 * 1000,
    refetchInterval: 60 * 60 * 1000,
  });

export function AiosUpdatesCard() {
  const sections = useQuery({ queryKey: ["settings-sections"], queryFn: () => api<SettingsSections>("GET", "/api/settings/sections") });
  const status = useAiosUpdates();
  const saved = (sections.data?.sections.aios_updates?.value ?? {}) as AiosUpdatesSettings;
  if (!sections.data || !status.data) return null;
  return <Form key={JSON.stringify(saved)} saved={saved} status={status.data} />;
}

function Form({ saved, status }: { saved: AiosUpdatesSettings; status: AiosUpdatesStatus }) {
  const t = useT(aiosUpdatesCardMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const before = { ...DEFAULTS, ...saved };
  const [enabled, setEnabled] = useState(before.enabled);
  const [schedule, setSchedule] = useState(() => parseSchedule(before.cron));
  const [repo, setRepo] = useState(before.repo);
  const [hint, setHint] = useState(before.hint);
  const cron = formatSchedule(schedule);
  const value: AiosUpdatesSettings = { enabled, cron, repo: repo.trim(), hint: hint.trim() };
  const dirty = JSON.stringify(value) !== JSON.stringify({ enabled: before.enabled, cron: before.cron, repo: before.repo, hint: before.hint });
  useUnsaved(dirty);
  const refetch = () => {
    void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
    void queryClient.invalidateQueries({ queryKey: ["aios-updates"] });
  };
  const save = useMutation({
    mutationFn: () => api("PUT", "/api/settings/sections/aios_updates", { value }),
    onSuccess: () => {
      toast.success(t("savedCommitted"));
      refetch();
    },
    onError: (e) => toast.error(e.message),
  });
  const check = useMutation({
    mutationFn: () => api<AiosUpdatesStatus>("POST", "/api/aios/updates/check"),
    onSuccess: (s) => {
      queryClient.setQueryData(["aios-updates"], s);
      const last = s.last;
      if (last?.error) toast.error(last.error);
      else if (last?.newer) toast.success(t("isAvailable", { version: last.latest }));
      else toast.success(t("upToDateToast"));
    },
    onError: (e) => toast.error(e.message),
  });
  const last = status.last;
  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex-1">
          <div className="font-medium">{t("title")}</div>
          <p className="text-sm text-muted-foreground">
            {t("description")}
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
          {check.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />} {t("checkNow")}
        </Button>
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || cron.length === 0 || !value.repo || save.isPending}>
          <Save /> {common("save")}
        </Button>
      </div>

      <div className="space-y-2 rounded-lg border p-3 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span>{t.rich("thisIs", { version: <span className="font-medium">ai-os {status.current}</span> })}</span>
          {last?.newer ? (
            <Badge variant="warning">{t("badgeAvailable", { version: last.latest })}</Badge>
          ) : last?.latest ? (
            <Badge variant="success">{t("upToDate")}</Badge>
          ) : last?.error ? (
            <Badge variant="destructive">{t("notChecked")}</Badge>
          ) : null}
          {last?.newer && last.url ? (
            <a className="inline-flex items-center gap-1 text-primary underline underline-offset-2" href={last.url} target="_blank" rel="noreferrer">
              {t("whatIsNew")} <ExternalLink className="size-3" />
            </a>
          ) : null}
        </div>
        {last?.error ? <p className="text-destructive">{last.error}</p> : null}
        {last?.newer && last.notes ? <pre className="max-h-48 overflow-auto font-sans text-xs whitespace-pre-wrap text-muted-foreground">{last.notes}</pre> : null}
        {last?.newer && status.hint ? (
          <p className="text-muted-foreground">
            {t.rich("toUpdate", { command: <code className="rounded bg-muted px-1 py-0.5 text-xs">{status.hint}</code> })}
          </p>
        ) : null}
        <div className="flex flex-wrap gap-2">
          {status.enabled && status.next_run_at ? <Badge variant="secondary">{t("next", { when: when(status.next_run_at) })}</Badge> : <Badge variant="outline">{t("notScheduled")}</Badge>}
          {last ? <Badge variant="outline">{t("lastChecked", { when: when(last.checked_at) })}</Badge> : null}
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm">
        <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("onSchedule")} /> {t("onSchedule")}
      </label>
      <ScheduleFields schedule={schedule} onChange={setSchedule} />

      <div className="grid gap-3 sm:grid-cols-2">
        <Label>
          {t("repository")}
          <Input value={repo} onChange={(e) => setRepo(e.target.value)} placeholder="laupas/ai-os" spellCheck={false} />
          <Hint>{t("repositoryHint")}</Hint>
        </Label>
        <Label>
          {t("howUpdated")}
          <Input value={hint} onChange={(e) => setHint(e.target.value)} placeholder="docker compose pull && docker compose up -d" spellCheck={false} />
          <Hint>{t("howUpdatedHint")}</Hint>
        </Label>
      </div>
    </Card>
  );
}
