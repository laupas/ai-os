import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CloudDownload, CloudUpload, Copy, GitBranch, GitCompare, GitMerge, KeyRound, Plus, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type GitBranchRow, type GitCommit, type GitOverview, type GitRemoteInfo, type RemoteResult } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { when } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { gitPageMessages } from "@/i18n/messages/git-page";

export const useRemote = () => useQuery({ queryKey: ["git-remote"], queryFn: () => api<GitRemoteInfo>("GET", "/api/git/remote") });

export const useGit = () => useQuery({ queryKey: ["git"], queryFn: () => api<GitOverview>("GET", "/api/git"), refetchInterval: 30_000 });

/** The Git tab of Settings: the configuration repository's remote and branches. */
export function GitPanel() {
  const t = useT(gitPageMessages);
  const { data, isLoading, error } = useGit();
  const [creating, setCreating] = useState(false);
  const [merging, setMerging] = useState<string | null>(null);
  const [switching, setSwitching] = useState<string | null>(null);
  const [resetting, setResetting] = useState<string | null>(null);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start gap-3">
        <p className="min-w-0 flex-1 text-sm text-muted-foreground">
          {t("intro")}
        </p>
        <Button onClick={() => setCreating(true)} disabled={!data}>
          <Plus /> {t("newBranch")}
        </Button>
      </div>
      {isLoading ? <Loading /> : null}
      {error ? <ErrorBox error={error} /> : null}
      <RemoteCard />
      {data ? <OpenChanges data={data} /> : null}
      <div className="grid gap-3">
        {data?.branches.map((b) => (
          <BranchCard
            key={b.name}
            branch={b}
            data={data}
            onMerge={() => setMerging(b.name)}
            onSwitch={() => setSwitching(b.name)}
            onReset={() => setResetting(b.name)}
          />
        ))}
      </div>
      {data ? <NewBranch open={creating} onOpenChange={setCreating} data={data} /> : null}
      {data && merging ? <MergeDialog source={merging} data={data} onClose={() => setMerging(null)} /> : null}
      {data && switching ? <SwitchDialog branch={switching} data={data} onClose={() => setSwitching(null)} /> : null}
      {data && resetting ? <ResetDialog branch={resetting} data={data} onClose={() => setResetting(null)} /> : null}
    </div>
  );
}

function useRefreshAll() {
  const queryClient = useQueryClient();
  // Switching or merging into the running branch changes every configuration page.
  return () => void queryClient.invalidateQueries();
}

function BranchCard({
  branch: b,
  data,
  onMerge,
  onSwitch,
  onReset,
}: {
  branch: GitBranchRow;
  data: GitOverview;
  onMerge: () => void;
  onSwitch: () => void;
  onReset: () => void;
}) {
  const t = useT(gitPageMessages);
  const common = useT(commonMessages);
  const refreshAll = useRefreshAll();
  const { data: remote } = useRemote();
  const onRemote = remote?.url ? remote.branches[b.name] : undefined;
  const push = async () => {
    try {
      const result = await api<RemoteResult>("POST", "/api/git/push", { branch: b.name });
      toast.success(result.message || t("pushed"));
    } catch (e) {
      toast.error((e as Error).message);
    }
    refreshAll();
  };
  const pull = async () => {
    const response = await fetch("/api/git/pull", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Aios": "1" },
      body: JSON.stringify({ branch: b.name }),
    });
    if (response.status === 409) toast.error(t("notPulledConflicts", { files: (await response.json()).conflicts.join(", ") }));
    else if (!response.ok) toast.error(await response.text());
    else toast.success(t("upToDate", { branch: b.name }));
    refreshAll();
  };
  const confirm = useConfirm();
  const [files, setFiles] = useState<{ status: string; path: string }[] | null>(null);
  const compare = async () => {
    if (files) return setFiles(null);
    try {
      const result = await api<{ files: { status: string; path: string }[] }>("GET", `/api/git/compare?branch=${encodeURIComponent(b.name)}`);
      setFiles(result.files);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const remove = async (force = false) => {
    const ok = await confirm({
      title: t("deleteTitle", { branch: b.name }),
      body: force ? t("deleteForceBody") : t("deleteBody"),
      action: common("delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await api("POST", "/api/git/delete", { branch: b.name, force });
      refreshAll();
    } catch (e) {
      const message = (e as Error).message;
      if (!force && message.includes("delete it anyway")) return remove(true);
      toast.error(message);
    }
  };
  const label: Record<string, "added" | "changed" | "deleted" | "renamed"> = { A: "added", M: "changed", D: "deleted", R: "renamed" };
  return (
    <Card className="p-4">
      <div className="flex items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
          <GitBranch className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <code className="font-medium">{b.name}</code>
            {b.current ? <Badge variant="success">{t("running")}</Badge> : null}
            {b.name === data.protected ? <Badge variant="secondary">main</Badge> : null}
            {!b.current && (b.ahead || b.behind) ? (
              <span className="text-xs text-muted-foreground">
                {t("aheadBehind", { ahead: b.ahead, behind: b.behind, branch: data.current })}
              </span>
            ) : null}
            {!b.current && !b.ahead && !b.behind ? <span className="text-xs text-muted-foreground">{t("sameAs", { branch: data.current })}</span> : null}
          </div>
          {remote?.url ? (
            <p className="mt-0.5 text-xs text-muted-foreground">
              {onRemote === null
                ? t("notOnRemote")
                : onRemote === undefined
                  ? ""
                  : onRemote.ahead === 0 && onRemote.behind === 0
                    ? t("sameAsRemote")
                    : t("remoteAheadBehind", { ahead: onRemote.ahead, behind: onRemote.behind })}
            </p>
          ) : null}
          <p className="mt-1 truncate text-sm">{b.subject}</p>
          <p className="text-xs text-muted-foreground">
            {b.author} · {when(b.date)} · <code>{b.commit.slice(0, 7)}</code>
          </p>
        </div>
      </div>
      {files ? (
        <div className="mt-3 rounded-md border bg-muted/30 p-2 text-xs">
          {files.length === 0 ? (
            <span className="text-muted-foreground">{t("noChangesSince", { branch: data.current })}</span>
          ) : (
            <>
              <div className="mb-1 text-muted-foreground">
                {t("changedSince", { branch: b.name, base: data.current })}
              </div>
              {files.map((f) => (
                <div key={f.path}>
                  <span className="inline-block w-16 text-muted-foreground">{label[f.status] ? t(label[f.status]) : f.status}</span>
                  <code>{f.path}</code>
                </div>
              ))}
            </>
          )}
        </div>
      ) : null}
      <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
        {!b.current ? (
          <Button size="sm" onClick={onSwitch}>
            <GitBranch /> {t("switchToIt")}
          </Button>
        ) : null}
        {!b.current ? (
          <Button size="sm" variant="outline" onClick={compare}>
            <GitCompare /> {files ? t("hideChanges") : t("changes")}
          </Button>
        ) : null}
        <Button size="sm" variant="outline" onClick={onMerge} disabled={data.branches.length < 2}>
          <GitMerge /> {t("mergeInto")}
        </Button>
        {remote?.url && (onRemote === null || (onRemote && onRemote.ahead > 0)) ? (
          <Button size="sm" variant="outline" onClick={push}>
            <CloudUpload /> {t("push")}
          </Button>
        ) : null}
        {remote?.url && onRemote && onRemote.behind > 0 ? (
          <Button size="sm" variant="outline" onClick={pull}>
            <CloudDownload /> {t("pull")}
          </Button>
        ) : null}
        <Button size="sm" variant="outline" onClick={onReset} disabled={data.branches.length < 2 && !onRemote}>
          <RotateCcw /> {t("resetTo")}
        </Button>
        <span className="flex-1" />
        {!b.current && b.name !== data.protected ? (
          <Button size="sm" variant="ghost" className="text-destructive" onClick={() => remove()}>
            <Trash2 /> {common("delete")}
          </Button>
        ) : null}
      </div>
    </Card>
  );
}

function NewBranch({ open, onOpenChange, data }: { open: boolean; onOpenChange: (open: boolean) => void; data: GitOverview }) {
  const t = useT(gitPageMessages);
  const common = useT(commonMessages);
  const refreshAll = useRefreshAll();
  const [name, setName] = useState("");
  const [start, setStart] = useState(data.current);
  const [switchNow, setSwitchNow] = useState(true);
  const create = async () => {
    try {
      await api("POST", "/api/git/branches", { name: name.trim(), start });
      if (switchNow) await api("POST", "/api/git/switch", { branch: name.trim() });
      toast.success(switchNow ? t("createdRunning", { name }) : t("created", { name }));
      setName("");
      onOpenChange(false);
      refreshAll();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogTitle>{t("newBranch")}</DialogTitle>
        <DialogDescription>{t("newBranchDescription")}</DialogDescription>
        <Label>
          {common("name")}
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="try-new-prompts" autoFocus />
          <Hint>{t("nameHint")}</Hint>
        </Label>
        <Label>
          {t("from")}
          <NativeSelect value={start} onChange={(e) => setStart(e.target.value)}>
            {data.branches.map((b) => (
              <option key={b.name} value={b.name}>
                {b.current ? t("optionRunning", { name: b.name }) : b.name}
              </option>
            ))}
          </NativeSelect>
        </Label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={switchNow} onChange={(e) => setSwitchNow(e.target.checked)} disabled={!data.clean} /> {t("switchNow")}
        </label>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {common("cancel")}
          </Button>
          <Button onClick={create} disabled={!name.trim()}>
            {common("create")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// Message keys, translated where shown.
const EDIT_LABEL: Record<string, "added" | "changed" | "deleted" | "renamed" | "newFile"> = { A: "added", M: "changed", D: "deleted", R: "renamed", "?": "newFile" };

function EditList({ files }: { files: { status: string; path: string }[] }) {
  const t = useT(gitPageMessages);
  return (
    <div className="max-h-48 overflow-auto rounded-md border bg-muted/30 p-2 text-xs">
      {files.map((f) => (
        <div key={f.path}>
          <span className="inline-block w-16 text-muted-foreground">{EDIT_LABEL[f.status] ? t(EDIT_LABEL[f.status]) : f.status}</span>
          <code>{f.path}</code>
        </div>
      ))}
    </div>
  );
}

/** What is not committed, not pushed and not pulled yet; only shown when something is. */
function OpenChanges({ data }: { data: GitOverview }) {
  const t = useT(gitPageMessages);
  const { data: remote } = useRemote();
  const commits = remote?.url ? Object.entries(remote.commits ?? {}) : [];
  if (data.clean && commits.length === 0) return null;
  return (
    <Card className="mb-3 space-y-3 border-warning/50 p-3 text-sm">
      <div className="font-medium">{t("openChanges")}</div>
      {data.clean ? null : <Uncommitted data={data} />}
      {commits.map(([branch, open]) => (
        <div key={branch} className="space-y-2">
          {open.to_push.length ? (
            <CommitList
              title={
                remote?.branches[branch] === null
                  ? t("notPushedNotOnRemote", { branch })
                  : t("notPushedFrom", { branch, count: remote?.branches[branch]?.ahead ?? open.to_push.length })
              }
              commits={open.to_push}
            />
          ) : null}
          {open.to_pull.length ? (
            <CommitList title={t("notPulledInto", { branch, count: remote?.branches[branch]?.behind ?? open.to_pull.length })} commits={open.to_pull} />
          ) : null}
        </div>
      ))}
      {commits.length ? <Hint>{t("asOfLastFetch")}</Hint> : null}
    </Card>
  );
}

function CommitList({ title, commits }: { title: string; commits: GitCommit[] }) {
  const t = useT(gitPageMessages);
  const [open, setOpen] = useState<string | null>(null);
  return (
    <div>
      <div className="mb-1 text-xs font-medium">{title}</div>
      <div className="max-h-56 overflow-auto rounded-md border bg-muted/30 p-2 text-xs">
        {commits.map((c) => (
          <div key={c.commit}>
            <button type="button" className="flex w-full gap-2 text-left hover:underline" onClick={() => setOpen(open === c.commit ? null : c.commit)}>
              <code className="text-muted-foreground">{c.commit.slice(0, 7)}</code>
              <span className="min-w-0 flex-1 truncate">{c.subject}</span>
              <span className="shrink-0 text-muted-foreground">
                {c.author} · {when(c.date)}
              </span>
            </button>
            {open === c.commit ? (
              <div className="mb-1 ml-14">
                {c.files.map(([status, path]) => (
                  <div key={path}>
                    <span className="inline-block w-16 text-muted-foreground">{EDIT_LABEL[status] ? t(EDIT_LABEL[status]) : status}</span>
                    <code>{path}</code>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ))}
      </div>
    </div>
  );
}

/** Edits made in the repository outside the console: what they are, and committing or discarding them. */
function Uncommitted({ data }: { data: GitOverview }) {
  const t = useT(gitPageMessages);
  const refreshAll = useRefreshAll();
  const [busy, setBusy] = useState(false);
  const [discarding, setDiscarding] = useState(false);
  const commit = async () => {
    setBusy(true);
    try {
      await api("POST", "/api/git/uncommitted", { action: "commit" });
      toast.success(t("committedTo", { branch: data.current }));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  return (
    <div className="space-y-2 rounded-md border border-destructive/40 bg-destructive/5 p-2">
      <div className="text-xs font-medium text-destructive">{t("notCommittedOn", { branch: data.current })}</div>
      <div className="text-xs text-muted-foreground">{t("runsCommitted")}</div>
      <EditList files={data.uncommitted} />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" disabled={busy} onClick={commit}>
          {t("commitTo", { branch: data.current })}
        </Button>
        <Button size="sm" variant="ghost" className="text-destructive" disabled={busy} onClick={() => setDiscarding(true)}>
          <Trash2 /> {t("discard")}
        </Button>
      </div>
      {discarding ? <DiscardDialog data={data} onClose={() => setDiscarding(false)} /> : null}
    </div>
  );
}

/** Discarding says file by file what happens, and only goes ahead once the branch's name is typed. */
function DiscardDialog({ data, onClose }: { data: GitOverview; onClose: () => void }) {
  const t = useT(gitPageMessages);
  const common = useT(commonMessages);
  const refreshAll = useRefreshAll();
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const gone = data.uncommitted.filter((f) => f.status === "?" || f.status === "A");
  const back = data.uncommitted.filter((f) => f.status !== "?" && f.status !== "A");
  const go = async () => {
    setBusy(true);
    try {
      await api("POST", "/api/git/uncommitted", { action: "discard" });
      toast.success(t("discarded"));
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>{t("discardTitle")}</DialogTitle>
        <DialogDescription>{t("discardBody", { branch: data.current })}</DialogDescription>
        <div className="space-y-2 text-sm">
          {gone.length ? (
            <div>
              <div className="mb-1 text-xs font-medium text-destructive">{t("discardDeletes")}</div>
              <EditList files={gone} />
            </div>
          ) : null}
          {back.length ? (
            <div>
              <div className="mb-1 text-xs font-medium">{t("discardRestores")}</div>
              <EditList files={back} />
            </div>
          ) : null}
          <Label htmlFor="discard-branch">{t("discardTypeBranch", { branch: data.current })}</Label>
          <Input id="discard-branch" autoComplete="off" value={typed} onChange={(e) => setTyped(e.target.value)} />
        </div>
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="outline" onClick={onClose}>
            {common("cancel")}
          </Button>
          <Button variant="destructive" disabled={busy || typed.trim() !== data.current} onClick={go}>
            <Trash2 /> {t("discard")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function SwitchDialog({ branch, data, onClose }: { branch: string; data: GitOverview; onClose: () => void }) {
  const t = useT(gitPageMessages);
  const common = useT(commonMessages);
  const refreshAll = useRefreshAll();
  const [busy, setBusy] = useState(false);
  const go = async (edits: "refuse" | "commit" | "discard" | "carry") => {
    setBusy(true);
    try {
      await api("POST", "/api/git/switch", { branch, edits });
      toast.success(t("nowRuns", { branch }));
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>{t("switchTitle", { branch })}</DialogTitle>
        <DialogDescription>{t("switchDescription")}</DialogDescription>
        {data.clean ? null : (
          <div className="space-y-2 text-sm">
            <p>{t.rich("uncommittedEdits", { current: <code>{data.current}</code>, branch: <code>{branch}</code> })}</p>
            <EditList files={data.uncommitted} />
          </div>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            {common("cancel")}
          </Button>
          {data.clean ? (
            <Button onClick={() => go("refuse")} disabled={busy}>
              <GitBranch /> {t("switch")}
            </Button>
          ) : (
            <>
              <Button variant="outline" className="text-destructive" onClick={() => go("discard")} disabled={busy}>
                {t("discardAndSwitch")}
              </Button>
              <Button variant="outline" onClick={() => go("commit")} disabled={busy}>
                {t("commitAndSwitch", { branch: data.current })}
              </Button>
              <Button onClick={() => go("carry")} disabled={busy}>
                {t("takeAlong", { branch })}
              </Button>
            </>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** Points a branch at another one, or at the remote's copy of itself: the way out of a branch that went its own way. */
function ResetDialog({ branch, data, onClose }: { branch: string; data: GitOverview; onClose: () => void }) {
  const t = useT(gitPageMessages);
  const common = useT(commonMessages);
  const refreshAll = useRefreshAll();
  const { data: remote } = useRemote();
  const onRemote = remote?.url ? remote.branches[branch] : undefined;
  const targets = [...(onRemote ? [`origin/${branch}`] : []), ...data.branches.filter((b) => b.name !== branch).map((b) => b.name)];
  const [to, setTo] = useState(targets[0] ?? "");
  const [busy, setBusy] = useState(false);
  const running = branch === data.current;
  const lost = to === `origin/${branch}` && onRemote ? onRemote.ahead : null;
  const reset = async () => {
    setBusy(true);
    try {
      if (to.startsWith("origin/")) await api("POST", "/api/git/fetch").catch(() => undefined);
      await api("POST", "/api/git/reset", { branch, to });
      toast.success(t("resetDone", { branch, to }));
      onClose();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>{t("resetTitle", { branch })}</DialogTitle>
        <DialogDescription>{t("resetDescription", { branch })}</DialogDescription>
        <Label>
          {t("to")}
          <NativeSelect value={to} onChange={(e) => setTo(e.target.value)}>
            {targets.map((target) => (
              <option key={target} value={target}>
                {target.startsWith("origin/") ? t("onRemoteFetched", { target }) : target}
              </option>
            ))}
          </NativeSelect>
        </Label>
        <div className="rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs">
          {lost ? t("resetDropCount", { count: lost, branch }) : t("resetDropAll", { branch })}
          {running ? ` ${t("resetRunning")}` : ""}
        </div>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            {common("cancel")}
          </Button>
          <Button variant="destructive" onClick={reset} disabled={busy || !to}>
            <RotateCcw /> {t("reset")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function MergeDialog({ source, data, onClose }: { source: string; data: GitOverview; onClose: () => void }) {
  const t = useT(gitPageMessages);
  const common = useT(commonMessages);
  const refreshAll = useRefreshAll();
  const targets = data.branches.filter((b) => b.name !== source);
  const [into, setInto] = useState(targets.find((b) => b.name === data.protected)?.name ?? targets[0]?.name ?? "");
  const [conflicts, setConflicts] = useState<string[] | null>(null);
  const running = into === data.current;
  const merge = async () => {
    try {
      const response = await fetch("/api/git/merge", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Aios": "1" },
        body: JSON.stringify({ source, into }),
      });
      if (response.status === 409) return setConflicts((await response.json()).conflicts);
      if (!response.ok) throw new Error(await response.text());
      toast.success(`${t("merged", { source, into })}${running ? ` ${t("runsFromNextTurn")}` : ""}`);
      onClose();
      refreshAll();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogTitle>{t("mergeTitle", { source })}</DialogTitle>
        <DialogDescription>{t("mergeDescription", { source })}</DialogDescription>
        <Label>
          {t("into")}
          <NativeSelect value={into} onChange={(e) => (setInto(e.target.value), setConflicts(null))}>
            {targets.map((b) => (
              <option key={b.name} value={b.name}>
                {b.current ? t("optionRunning", { name: b.name }) : b.name}
              </option>
            ))}
          </NativeSelect>
          <Hint>{running ? t("mergeRunningHint") : t("mergeKeepsHint", { branch: data.current })}</Hint>
        </Label>
        {conflicts ? (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs">
            <div className="font-medium">{t("notMerged")}</div>
            {conflicts.map((f) => (
              <code key={f} className="block">
                {f}
              </code>
            ))}
            <div className="mt-1 text-muted-foreground">{t("makeAgree")}</div>
          </div>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            {common("cancel")}
          </Button>
          <Button onClick={merge} disabled={!into}>
            <GitMerge /> {t("merge")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** owner/repo of a GitHub address, for links to its settings. */
function githubRepo(url: string): string | null {
  const m = url.match(/github\.com[:/]([^/]+\/[^/.]+?)(\.git)?$/);
  return m ? m[1] : null;
}

/** Azure DevOps takes only RSA SSH keys. */
function azureDevOps(url: string): boolean {
  return /dev\.azure\.com|visualstudio\.com/.test(url);
}

function RemoteCard() {
  const t = useT(gitPageMessages);
  const common = useT(commonMessages);
  const { data: remote, isLoading } = useRemote();
  const refreshAll = useRefreshAll();
  const [editing, setEditing] = useState(false);
  const [url, setUrl] = useState("");
  const [auth, setAuth] = useState<"ssh" | "token">("ssh");
  const [token, setToken] = useState("");
  const [autoPush, setAutoPush] = useState(true);
  const [keyKind, setKeyKind] = useState<"ed25519" | "rsa">("ed25519");
  const [busy, setBusy] = useState(false);
  if (isLoading || !remote) return null;
  const configured = Boolean(remote.url);
  const startEditing = () => {
    setUrl(remote.url);
    setAuth(remote.auth === "token" ? "token" : "ssh");
    setToken("");
    setAutoPush(configured ? remote.auto_push : true);
    setKeyKind(remote.public_key?.startsWith("ssh-rsa ") || azureDevOps(remote.url) ? "rsa" : "ed25519");
    setEditing(true);
  };
  const act = async (label: string, run: () => Promise<unknown>) => {
    setBusy(true);
    try {
      const result = (await run()) as RemoteResult | undefined;
      toast.success(result?.message ? t("actionMessage", { label, message: result.message }) : t("actionDone", { label }));
    } catch (e) {
      toast.error(t("actionMessage", { label, message: (e as Error).message }));
    } finally {
      setBusy(false);
      refreshAll();
    }
  };
  const save = () =>
    act(common("saved"), async () => {
      await api("PUT", "/api/git/remote", { url: url.trim(), auth, token: token || null, auto_push: autoPush });
      setEditing(false);
    });
  const repo = githubRepo(editing ? url : remote.url);
  const copy = (text: string) => navigator.clipboard.writeText(text).then(() => toast.success(t("copiedDot")));
  return (
    <Card className="mb-3 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{t("remote")}</span>
        {configured ? <code className="truncate text-xs text-muted-foreground">{remote.url}</code> : null}
        {configured ? <Badge variant="outline">{remote.auth === "token" ? t("githubToken") : remote.auth === "ssh" ? t("sshKey") : t("noSignIn")}</Badge> : null}
        {configured && remote.auto_push ? <Badge variant="success">{t("autoPush")}</Badge> : null}
        <span className="flex-1" />
        {!editing ? (
          <Button size="sm" variant="outline" onClick={startEditing}>
            {configured ? common("edit") : t("setUp")}
          </Button>
        ) : null}
      </div>
      {!configured && !editing ? (
        <p className="mt-1 text-sm text-muted-foreground">{t("noRemote")}</p>
      ) : null}
      {configured && !editing ? (
        <>
          {remote.last ? (
            <p className={`mt-2 break-words text-xs ${remote.last.ok ? "text-muted-foreground" : "text-destructive"}`}>
              {t("last", { action: remote.last.action, result: remote.last.ok ? t("ok") : t("failed") })} · {when(remote.last.at)}
              {remote.last.message ? ` · ${remote.last.message}` : ""}
            </p>
          ) : null}
          <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
            <Button size="sm" variant="outline" disabled={busy} onClick={() => act(t("connection"), () => api("POST", "/api/git/remote/test"))}>
              <RefreshCw /> {t("testConnection")}
            </Button>
            <Button size="sm" variant="outline" disabled={busy} onClick={() => act(t("fetch"), () => api("POST", "/api/git/fetch"))}>
              <CloudDownload /> {t("fetch")}
            </Button>
            <Button size="sm" disabled={busy} onClick={() => act(t("push"), () => api("POST", "/api/git/push", {}))}>
              <CloudUpload /> {t("pushAll")}
            </Button>
          </div>
        </>
      ) : null}
      {editing ? (
        <div className="mt-3 space-y-4">
          <Tabs value={auth} onValueChange={(v) => setAuth(v as "ssh" | "token")}>
            <TabsList>
              <TabsTrigger value="ssh">{t("sshKey")}</TabsTrigger>
              <TabsTrigger value="token">{t("githubToken")}</TabsTrigger>
            </TabsList>
          </Tabs>
          <Label>
            {t("repoAddress")}
            <Input
              className="font-mono"
              value={url}
              onChange={(e) => {
                setUrl(e.target.value);
                if (azureDevOps(e.target.value)) setKeyKind("rsa");
              }}
              placeholder={auth === "ssh" ? "git@github.com:owner/ai-os-config.git" : "https://github.com/owner/ai-os-config.git"}
            />
            <Hint>{t("repoHint")}</Hint>
          </Label>
          {auth === "ssh" ? (
            <div className="space-y-2 text-sm">
              <div className="font-medium">{t("sshKey")}</div>
              {remote.public_key ? (
                <div className="flex items-start gap-2">
                  <code className="min-w-0 flex-1 break-all rounded-md border bg-muted/40 p-2 text-xs">{remote.public_key}</code>
                  <Button size="icon-sm" variant="outline" onClick={() => copy(remote.public_key!)} aria-label={common("copy")}>
                    <Copy />
                  </Button>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">{t("noKey")}</p>
              )}
              <div className="flex flex-wrap items-center gap-2">
                <NativeSelect className="w-auto" value={keyKind} onChange={(e) => setKeyKind(e.target.value as "ed25519" | "rsa")} aria-label={t("keyType")}>
                  <option value="ed25519">Ed25519 (GitHub, GitLab, Bitbucket)</option>
                  <option value="rsa">RSA 4096 (Azure DevOps)</option>
                </NativeSelect>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => act(t("key"), () => api("POST", "/api/git/remote/key", { kind: keyKind }))}
                  disabled={busy}
                >
                  <KeyRound /> {remote.public_key ? t("makeNewKey") : t("generateKey")}
                </Button>
                {repo ? (
                  <a className="text-xs underline" href={`https://github.com/${repo}/settings/keys/new`} target="_blank" rel="noreferrer">
                    {t("addDeployKey")}
                  </a>
                ) : null}
              </div>
              <Hint>
                {t("keyHint")}
              </Hint>
            </div>
          ) : (
            <Label>
              {t("githubToken")}
              <Input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder={remote.has_token ? t("tokenSet") : "github_pat_…"} />
              <Hint>
                {t.rich("tokenHint", {
                  scope: <em>Contents: read and write</em>,
                  link: (
                    <a className="underline" href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noreferrer">
                      {t("createOne")}
                    </a>
                  ),
                })}
              </Hint>
            </Label>
          )}
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={autoPush} onCheckedChange={setAutoPush} /> {t("pushAutomatically")}
          </label>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={save} disabled={busy || !url.trim()}>
              {common("save")}
            </Button>
            <Button size="sm" variant="outline" onClick={() => setEditing(false)}>
              {common("cancel")}
            </Button>
            <span className="flex-1" />
            {configured ? (
              <Button size="sm" variant="ghost" className="text-destructive" onClick={() => act(t("removed"), async () => (await api("DELETE", "/api/git/remote"), setEditing(false)))}>
                {t("removeRemote")}
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}
    </Card>
  );
}
