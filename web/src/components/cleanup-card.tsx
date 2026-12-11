import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { formatSchedule, parseSchedule, ScheduleFields } from "@/components/store-updates-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { api, type CleanupKind, type CleanupSettings, type CleanupStatus, type SettingsSections } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { useUnsaved } from "@/lib/router";
import { when } from "@/lib/utils";

// The data cleanup: `cleanup` in aios.yaml, saved like any other section (a commit,
// applied at once), plus its state from /api/cleanup.

const DEFAULT_CRON = ["30 3 * * *"];

/** The kinds in the order the job cleans them, as the console names them. */
const KINDS: { key: CleanupKind; label: string; hint: string }[] = [
  { key: "conversations", label: "Chats", hint: "Whole conversations without a new message, with their messages, artifacts and images. Kept while a question in it is open or a workflow run in it is not finished." },
  { key: "messages", label: "Messages", hint: "Single messages (with their artifacts and images) in chats that are kept. The agent's session still knows what was said." },
  { key: "workflow_runs", label: "Workflow runs", hint: "Finished runs (done, failed, cancelled), counted from when they finished. Running and waiting ones stay." },
  { key: "approvals", label: "Questions and approvals", hint: "Answered or expired ones. Open ones stay." },
  { key: "transcripts", label: "Agent transcripts", hint: "The Claude CLI's session files. A chat whose transcript is gone goes on in a new session, without the earlier context." },
  { key: "usage", label: "Usage statistics", hint: "Whole months only: a month goes once all of it is older." },
  { key: "audit", label: "Audit trail", hint: "Entries of Settings → Security's trail. The configuration's git history is not touched; every cleanup is itself recorded." },
];

type Days = Record<CleanupKind, string>;

export function CleanupCard() {
  const sections = useQuery({ queryKey: ["settings-sections"], queryFn: () => api<SettingsSections>("GET", "/api/settings/sections") });
  const status = useQuery({ queryKey: ["cleanup"], queryFn: () => api<CleanupStatus>("GET", "/api/cleanup") });
  const saved = (sections.data?.sections.cleanup?.value ?? {}) as CleanupSettings;
  if (!sections.data || !status.data) return null;
  return <Form key={JSON.stringify(saved)} saved={saved} status={status.data} />;
}

function Form({ saved, status }: { saved: CleanupSettings; status: CleanupStatus }) {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [enabled, setEnabled] = useState(saved.enabled ?? false);
  const [schedule, setSchedule] = useState(() => parseSchedule(saved.cron ?? DEFAULT_CRON));
  const [days, setDays] = useState<Days>(() => Object.fromEntries(KINDS.map(({ key }) => [key, saved[key] ? String(saved[key]) : ""])) as Days);
  const cron = formatSchedule(schedule);
  const numbers = Object.fromEntries(KINDS.map(({ key }) => [key, days[key].trim() ? Number(days[key]) : null])) as Record<CleanupKind, number | null>;
  const invalid = KINDS.filter(({ key }) => numbers[key] !== null && !(Number.isInteger(numbers[key]) && (numbers[key] as number) >= 1));
  const value: CleanupSettings = { enabled, cron, ...numbers };
  const before: CleanupSettings = {
    enabled: saved.enabled ?? false,
    cron: saved.cron ?? DEFAULT_CRON,
    ...(Object.fromEntries(KINDS.map(({ key }) => [key, saved[key] ?? null])) as Record<CleanupKind, number | null>),
  };
  const dirty = JSON.stringify(value) !== JSON.stringify(before);
  useUnsaved(dirty);
  const save = useMutation({
    mutationFn: () => api("PUT", "/api/settings/sections/cleanup", { value }),
    onSuccess: () => {
      toast.success("Saved and committed. Applies at once.");
      void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      void queryClient.invalidateQueries({ queryKey: ["cleanup"] });
    },
    onError: (e) => toast.error(e.message),
  });
  const run = useMutation({
    mutationFn: () => api<CleanupStatus>("POST", "/api/cleanup/run"),
    onSuccess: (s) => {
      queryClient.setQueryData(["cleanup"], s);
      const errors = Object.entries(s.last?.errors ?? {});
      if (errors.length) toast.error(errors.map(([k, e]) => `${labelOf(k)}: ${e}`).join("; "));
      else toast.success(summary(s.last?.removed ?? {}) || "Nothing was old enough to delete.");
    },
    onError: (e) => toast.error(e.message),
  });
  const active = KINDS.filter(({ key }) => status.days[key]);
  const runNow = async () => {
    const list = active.map(({ key, label }) => `${label} older than ${status.days[key]} days`).join(", ");
    if (await confirm({ title: "Delete old data now?", body: `${list}. This cannot be undone; only a backup brings it back.`, action: "Delete", destructive: true }))
      run.mutate();
  };
  const last = status.last;
  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex-1">
          <div className="font-medium">Data cleanup</div>
          <p className="text-sm text-muted-foreground">Deletes old data on a schedule. A kind without a number of days is kept for ever.</p>
        </div>
        <Button size="sm" variant="outline" onClick={runNow} disabled={dirty || active.length === 0 || run.isPending} title={dirty ? "Save first" : undefined}>
          {run.isPending ? <Loader2 className="animate-spin" /> : <Trash2 />} Run now
        </Button>
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || cron.length === 0 || invalid.length > 0 || save.isPending}>
          <Save /> Save
        </Button>
      </div>

      <div className="space-y-2 rounded-lg border p-3 text-sm">
        {last ? (
          <p>
            Last run {when(last.ran_at)}: {summary(last.removed) || "nothing was old enough"}.
          </p>
        ) : (
          <p className="text-muted-foreground">It has not run yet.</p>
        )}
        {Object.entries(last?.errors ?? {}).map(([key, error]) => (
          <p key={key} className="text-destructive">
            {labelOf(key)}: {error}
          </p>
        ))}
        <div className="flex flex-wrap gap-2">
          {status.enabled && status.next_run_at ? <Badge variant="secondary">next {when(status.next_run_at)}</Badge> : <Badge variant="outline">not scheduled</Badge>}
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm">
        <Switch checked={enabled} onCheckedChange={setEnabled} aria-label="Clean on a schedule" /> Clean on a schedule
      </label>
      <ScheduleFields schedule={schedule} onChange={setSchedule} />

      <div className="divide-y rounded-lg border">
        {KINDS.map(({ key, label, hint }) => (
          <div key={key} className="flex flex-wrap items-center gap-3 p-3 sm:flex-nowrap">
            <div className="min-w-0 flex-1">
              <div className="text-sm font-medium">{label}</div>
              <p className="text-xs text-muted-foreground">{hint}</p>
            </div>
            <div className="flex items-center gap-2 text-sm">
              <Input
                className="w-24"
                type="number"
                min={1}
                inputMode="numeric"
                placeholder="keep"
                aria-label={`${label}: days to keep`}
                aria-invalid={invalid.some((k) => k.key === key) || undefined}
                value={days[key]}
                onChange={(e) => setDays({ ...days, [key]: e.target.value })}
              />
              <span className="text-muted-foreground">days</span>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}

function labelOf(key: string) {
  return KINDS.find((k) => k.key === key)?.label ?? key;
}

/** "3 Chats, Usage statistics cleaned": what a run deleted, without the kinds that found nothing. */
function summary(removed: Partial<Record<string, number | null>>) {
  return Object.entries(removed)
    .filter(([, n]) => n !== 0)
    .map(([key, n]) => (n === null || n === undefined ? `${labelOf(key)} cleaned` : `${n} ${labelOf(key).toLowerCase()} deleted`))
    .join(", ");
}
