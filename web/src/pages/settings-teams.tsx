import { useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2, UsersRound } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ListView } from "@/components/list-view";
import { ErrorBox, Loading } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api, type Settings, type TeamRow } from "@/lib/api";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsTeamsMessages } from "@/i18n/messages/settings-teams";
import { useConfirm } from "@/lib/confirm";
import { useTeams } from "@/lib/use-teams";

/** Teams: people who share memories, conversations, agents and connectors. Only administrators manage them. */
export function TeamsPanel({ data }: { data: Settings }) {
  const t = useT(settingsTeamsMessages);
  const c = useT(commonMessages);
  const { data: teams, isLoading, error } = useTeams();
  const [editing, setEditing] = useState<TeamRow | "new" | null>(null);
  if (isLoading) return <Loading />;
  if (error || !teams) return <ErrorBox error={error} />;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start gap-3">
        <p className="min-w-0 flex-1 text-sm text-muted-foreground">
          {t("intro")}
        </p>
        <Button onClick={() => setEditing("new")}>
          <Plus /> {t("newTeam")}
        </Button>
      </div>
      <ListView items={teams} noun={t("noun")} keyOf={(team) => team.id} text={(team) => `${team.name} ${team.id} ${team.description} ${team.members.map((m) => m.name).join(" ")}`} empty={t("empty")}>
        {(team) => (
          <Card className="p-4">
            <div className="flex items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                <UsersRound className="size-4" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">{team.name}</span>
                  <code className="text-xs text-muted-foreground">{team.id}</code>
                </div>
                {team.description ? <p className="text-xs text-muted-foreground">{team.description}</p> : null}
                <p className="mt-1 text-xs text-muted-foreground">
                  {team.members.length === 0
                    ? t("noMembers")
                    : team.members.length <= 5
                      ? t("membersList", { names: team.members.map((m) => m.name).join(", ") })
                      : t("membersMore", {
                          count: team.members.length,
                          names: team.members
                            .slice(0, 3)
                            .map((m) => m.name)
                            .join(", "),
                          more: team.members.length - 3,
                        })}
                </p>
              </div>
              <Button size="sm" variant="outline" onClick={() => setEditing(team)}>
                <Pencil /> {c("edit")}
              </Button>
            </div>
          </Card>
        )}
      </ListView>
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-xl">
          {editing !== null ? <TeamForm team={editing === "new" ? null : editing} data={data} onDone={() => setEditing(null)} /> : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

function TeamForm({ team: t, data, onDone }: { team: TeamRow | null; data: Settings; onDone: () => void }) {
  const m = useT(settingsTeamsMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [name, setName] = useState(t?.name ?? "");
  const [description, setDescription] = useState(t?.description ?? "");
  const [members, setMembers] = useState(new Set(t?.members.flatMap((m) => (m.id ? [m.id] : [])) ?? []));
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["teams"] });
    void queryClient.invalidateQueries({ queryKey: ["settings"] });
  };
  const wanted = search.trim().toLowerCase();
  // Members first, then the rest; a search narrows both.
  const people = [...data.users]
    .filter((u) => !wanted || `${u.name} ${u.aliases.join(" ")} ${u.accounts.map((a) => a.address).join(" ")}`.toLowerCase().includes(wanted))
    .sort((a, b) => Number(members.has(b.id)) - Number(members.has(a.id)) || a.name.localeCompare(b.name));
  const save = async () => {
    setBusy(true);
    try {
      const body = { name: name.trim(), description: description.trim(), member_ids: [...members] };
      if (t) await api("PUT", `/api/teams/${encodeURIComponent(t.id)}`, body);
      else await api("POST", "/api/teams", body);
      toast.success(m("saved"));
      refresh();
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    if (!t) return;
    if (
      !(await confirm({
        title: m("deleteTitle", { name: t.name }),
        body: m("deleteBody"),
        action: c("delete"),
        destructive: true,
      }))
    )
      return;
    try {
      await api("DELETE", `/api/teams/${encodeURIComponent(t.id)}`);
      refresh();
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <form
      className="flex h-full flex-col"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <SheetHeader className="border-b">
        <SheetTitle>{t ? t.name : m("newTeam")}</SheetTitle>
        <SheetDescription>{t ? m("idAppliesAtOnce", { id: t.id }) : m("appliesAtOnce")}</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        <Label>
          {c("name")}
          <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder={m("namePlaceholder")} />
          {t ? null : <Hint>{m("idHint")}</Hint>}
        </Label>
        <Label>
          {c("description")}
          <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder={m("descriptionPlaceholder")} />
        </Label>
        <div className="space-y-2">
          <div className="text-sm font-medium">
            {m("members")} <span className="font-normal text-muted-foreground">({members.size})</span>
          </div>
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={m("searchPlaceholder")} />
          <div className="max-h-80 overflow-y-auto rounded-md border px-2">
            {people.map((u) => (
              <CheckRow
                key={u.id}
                label={u.name}
                checked={members.has(u.id)}
                onChange={(on) => {
                  const next = new Set(members);
                  if (on) next.add(u.id);
                  else next.delete(u.id);
                  setMembers(next);
                }}
              />
            ))}
            {people.length === 0 ? <p className="py-2 text-xs text-muted-foreground">{m("nobodyMatches")}</p> : null}
          </div>
          <Hint>{m("membersHint")}</Hint>
        </div>
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={busy || !name.trim()} className="flex-1 sm:flex-none">
          {t ? c("save") : c("create")}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          {c("cancel")}
        </Button>
        <span className="flex-1" />
        {t ? (
          <Button type="button" variant="ghost" className="text-destructive" onClick={remove}>
            <Trash2 /> {c("delete")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}
