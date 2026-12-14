import { useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Sparkles } from "lucide-react";
import { RenameButton } from "@/components/rename-button";
import { useState } from "react";
import { toast } from "sonner";
import { byText, ListView } from "@/components/list-view";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { HistoryButton } from "@/components/history-button";
import { DuplicateButton } from "@/components/duplicate-button";
import { InstalledVersion } from "@/components/installed-version";
import { StoreUpdateButton } from "@/components/store-update-button";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Hint, Input, Label, Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api, type Skill } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { href } from "@/lib/router";
import { useAgents } from "./agents-page";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { skillsPageMessages } from "@/i18n/messages/skills-page";

export function SkillsPage() {
  const t = useT(skillsPageMessages);
  const common = useT(commonMessages);
  const { data, isLoading, error } = useAgents();
  const [editing, setEditing] = useState<Skill | "new" | null>(null);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  return (
    <Page className="max-w-3xl">
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <Button onClick={() => setEditing("new")}>
            <Plus /> {t("newSkill")}
          </Button>
        }
      />
      <ListView
        items={data.skills}
        noun={t("noun")}
        sorts={[{ label: common("name"), compare: byText((s: Skill) => s.name) }]}
        keyOf={(s) => s.name}
        text={(s) => `${s.name} ${s.description}`}
        facets={[{ label: t("facetAgents"), value: (s) => (s.agents.length ? s.agents : "unused"), optionLabel: (v) => (v === "unused" ? t("unused") : v) }]}
        empty={t("empty")}
      >
        {(s) => <SkillCard skill={s} onEdit={() => setEditing(s)} />}
      </ListView>
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-2xl">
          {editing !== null ? <SkillForm skill={editing === "new" ? null : editing} onDone={() => setEditing(null)} /> : null}
        </SheetContent>
      </Sheet>
    </Page>
  );
}

function SkillCard({ skill, onEdit }: { skill: Skill; onEdit: () => void }) {
  const t = useT(skillsPageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  return (
    <Card className="p-4">
      <div className="flex items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
          <Sparkles className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{skill.name}</span>
            <InstalledVersion kind="skill" id={skill.name} />
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{skill.description}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            {t.rich("usedBy", {
              agents: skill.agents.length
                ? skill.agents.map((a, i) => (
                    <span key={a}>
                      {i ? ", " : ""}
                      <a className="underline" href={href("agents", a)}>
                        {a}
                      </a>
                    </span>
                  ))
                : t("noAgentYet"),
            })}
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={onEdit}>
          <Pencil /> {common("edit")}
        </Button>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2 border-t pt-3">
        <DuplicateButton
          what={t("duplicateWhat")}
          original={skill.name}
          create={(copy) => api("POST", "/api/skills", { name: copy, description: skill.description, content: skill.content })}
          onDone={() => void queryClient.invalidateQueries({ queryKey: ["agents"] })}
        />
        <span className="flex-1" />
        <StoreUpdateButton kind="skill" id={skill.name} />
      </div>
    </Card>
  );
}

function SkillForm({ skill: s, onDone }: { skill: Skill | null; onDone: () => void }) {
  const t = useT(skillsPageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [name, setName] = useState("");
  const [description, setDescription] = useState(s?.description ?? "");
  const [content, setContent] = useState(s?.content ?? "");
  const [busy, setBusy] = useState(false);
  const done = () => {
    void queryClient.invalidateQueries({ queryKey: ["agents"] });
    onDone();
  };
  const save = async () => {
    setBusy(true);
    try {
      const body = { description: description.trim(), content };
      if (s) await api("PUT", `/api/skills/${encodeURIComponent(s.name)}`, body);
      else await api("POST", "/api/skills", { ...body, name: name.trim() });
      toast.success(s ? t("savedNextTurn") : t("created"));
      done();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    if (!s) return;
    const ok = await confirm({ title: t("deleteTitle", { name: s.name }), body: t("deleteBody"), action: common("delete"), destructive: true });
    if (!ok) return;
    try {
      await api("DELETE", `/api/skills/${encodeURIComponent(s.name)}`);
      done();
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
        <SheetTitle className="flex flex-wrap items-center gap-2">
          {s ? s.name : t("newSkill")}
          {s ? <InstalledVersion kind="skill" id={s.name} /> : null}
          {s ? <RenameButton kind="skill" name={s.name} size="icon" onRenamed={() => onDone()} /> : null}
        </SheetTitle>
        <SheetDescription>{t("appliesNextTurn")}</SheetDescription>
      </SheetHeader>
      <div className="flex flex-1 flex-col gap-4 overflow-y-auto p-4">
        {s ? null : (
          <Label>
            {common("name")}
            <Input required pattern="[a-z][a-z0-9\-]*" value={name} onChange={(e) => setName(e.target.value)} placeholder="travel-style" />
            <Hint>{t("nameHint")}</Hint>
          </Label>
        )}
        <Label>
          {t("whenToUse")}
          <Textarea required rows={3} value={description} onChange={(e) => setDescription(e.target.value)} />
          <Hint>{t("whenToUseHint")}</Hint>
        </Label>
        <Label className="flex-1">
          {t("instructions")}
          <Textarea
            required
            spellCheck={false}
            className="min-h-80 flex-1 font-mono text-xs md:text-xs"
            value={content}
            onChange={(e) => setContent(e.target.value)}
          />
          <Hint>{t("instructionsHint")}</Hint>
        </Label>
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={busy} className="flex-1 sm:flex-none">
          {s ? common("save") : common("create")}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          {common("cancel")}
        </Button>
        {s ? <HistoryButton kind="skills" id={s.name} onRestored={onDone} /> : null}
        <span className="flex-1" />
        {s ? (
          <Button type="button" variant="ghost" className="text-destructive" onClick={remove}>
            {common("delete")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}
