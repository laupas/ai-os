import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowLeft, Bot, CalendarClock, ChevronDown, ClipboardCopy, Eraser, MessageSquarePlus, Printer, Sparkles, Target, Trash2, UsersRound } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { ApproveAllBar } from "@/components/approve-all-bar";
import { ListView } from "@/components/list-view";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { CheckRow } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { api, type Approval, type ChatAgent, type ConversationSummary } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { go, href } from "@/lib/router";
import { AI_NOTICE, AiNotice } from "@/components/ai-notice";
import { useMe } from "@/lib/use-me";
import { useGoals } from "@/lib/use-goals";
import { useTeams } from "@/lib/use-teams";
import { cn, when } from "@/lib/utils";
import { transcribe, useVoiceAvailable } from "@/lib/transcribe";
import { tr, useT } from "@/i18n/i18n";
import { chatPageMessages } from "@/i18n/messages/chat-page";
import { goalsPageMessages } from "@/i18n/messages/goals-page";
import { ConversationGoal } from "@/pages/goals/conversation-goal";
import { commonMessages } from "@/i18n/messages/common";
import { VoiceMode } from "@/pages/voice/voice-mode";
import { Composer } from "./composer";
import { conversationMarkdown } from "./conversation-markdown";
import { ActivityCard, ImageSource, AskCard, MessageView, StreamingView } from "./message-views";
import { PrintView } from "./print-view";
import { useLiveConversation } from "./use-live-conversation";

/** List and thread side by side on a wide screen; one at a time on a phone.
 * `#/chat/new` is the new-conversation view: on a phone it needs an address of its
 * own, since `#/chat` there is the list. With `talk` it opens in voice mode. */
export function ChatPage({ id, talk = false }: { id?: string; talk?: boolean }) {
  return (
    <div className="flex h-full overflow-clip">
      <aside className={cn("w-full shrink-0 border-r md:w-80 lg:w-96", id ? "hidden md:flex" : "flex")}>
        <ConversationList current={id} />
      </aside>
      <section className={cn("min-w-0 flex-1 flex-col overflow-clip", id ? "flex" : "hidden md:flex")}>
        {id && id !== "new" ? <Thread key={id} id={id} /> : <NewConversation talk={talk} />}
      </section>
    </div>
  );
}

function ConversationList({ current }: { current?: string }) {
  const t = useT(chatPageMessages);
  const { data: me } = useMe();
  const { data, isLoading, error } = useQuery({
    queryKey: ["conversations"],
    // As many as the server hands out, so the filter and the pages cover them all.
    queryFn: () => api<{ conversations: ConversationSummary[] }>("GET", "/api/conversations?limit=500"),
    refetchInterval: 30_000,
  });
  const [prune, setPrune] = useState(false);
  const g = useT(goalsPageMessages);
  // Goal titles, for the badge and the filter; only goals the caller may see.
  const { data: goals } = useGoals(true);
  const goalTitle = (id: string) => goals?.goals.find((x) => x.id === id)?.title ?? g("goal");
  return (
    <div className="flex min-w-0 flex-1 flex-col">
      <div className="flex items-center gap-2 border-b px-4 py-3">
        <h2 className="flex-1 font-semibold">{t("conversations")}</h2>
        <Button size="icon-sm" variant="ghost" onClick={() => setPrune(true)} aria-label={t("cleanUp")} title={t("deleteOld")}>
          <Eraser />
        </Button>
        {me?.chat ? (
          <Button size="sm" asChild>
            <a href={href("chat", "new")}>
              <MessageSquarePlus /> {t("new")}
            </a>
          </Button>
        ) : null}
      </div>
      <div className="flex-1 overflow-y-auto px-4 pt-3 pb-[calc(0.75rem+var(--safe-bottom))]">
        {isLoading ? <Loading /> : null}
        {error ? <ErrorBox error={error} /> : null}
        {data ? (
          <ListView
            items={data.conversations}
            noun={t("noun")}
            keyOf={(c) => c.id}
            text={(c) => [c.title, c.preview, c.agent, ...c.participants].filter(Boolean).join(" ")}
            facets={[
              { label: t("facetChannels"), value: (c) => c.channels },
              { label: t("facetAgents"), value: (c) => c.agent ?? "orchestrator" },
              { label: t("facetPeople"), value: (c) => c.participants },
              { label: t("facetSharing"), value: (c) => ((c.team_ids ?? []).length ? t("sharedWithTeamValue") : t("notShared")) },
              // `started` and `trigger` by name: the Triggers page links here with them.
              {
                id: "started",
                label: t("facetStarted"),
                value: (c) => (c.trigger_id ? "trigger" : "chat"),
                optionLabel: (v) => (v === "trigger" ? t("startedByTrigger") : t("startedInChat")),
              },
              { id: "trigger", label: t("facetTriggers"), value: (c) => c.trigger_id },
              // `goal` by id: a goal's page links here with it.
              { id: "goal", label: g("facetGoals"), value: (c) => c.goal_id, optionLabel: goalTitle },
            ]}
            empty={t("empty")}
            // minmax(0, 1fr): a grid column otherwise grows to the longest title,
            // which then no longer truncates and widens the page on a phone.
            className="-mx-4 grid-cols-[minmax(0,1fr)] gap-0 border-t"
          >
            {(c) => (
              <a
                href={href("chat", c.id)}
                className={cn("block min-w-0 border-b px-4 py-3 transition-colors hover:bg-accent/50", c.id === current && "bg-accent")}
              >
                <div className="flex items-baseline gap-2">
                  <span className="min-w-0 flex-1 truncate text-sm font-medium">{c.title || c.preview || t("noMessages")}</span>
                  <span className="shrink-0 text-xs text-muted-foreground">{when(c.last_at || c.updated_at)}</span>
                </div>
                <div className="mt-1 flex items-center gap-1.5 text-xs text-muted-foreground">
                  {c.agent ? (
                    <Badge variant="outline" className="gap-1 px-1.5 py-0 font-normal">
                      <Bot className="size-3" /> {c.agent}
                    </Badge>
                  ) : null}
                  {c.trigger_id ? (
                    <Badge variant="outline" className="gap-1 px-1.5 py-0 font-normal" title={t("startedByTrigger")}>
                      <CalendarClock className="size-3" /> {c.trigger_id}
                    </Badge>
                  ) : null}
                  {c.goal_id ? (
                    <Badge variant="outline" className="max-w-40 gap-1 px-1.5 py-0 font-normal" title={g("belongsToGoal", { title: goalTitle(c.goal_id) })}>
                      <Target className="size-3 shrink-0" /> <span className="truncate">{goalTitle(c.goal_id)}</span>
                    </Badge>
                  ) : null}
                  {c.channels.map((ch) => (
                    <Badge key={ch} variant="secondary" className="px-1.5 py-0 font-normal">
                      {ch}
                    </Badge>
                  ))}
                  {(c.team_ids ?? []).length ? <UsersRound className="size-3 shrink-0" aria-label={t("sharedWithTeam")} /> : null}
                  <span className="truncate">{c.participants.join(", ")}</span>
                </div>
              </a>
            )}
          </ListView>
        ) : null}
      </div>
      <PruneDialog open={prune} onOpenChange={setPrune} />
    </div>
  );
}

function PruneDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const t = useT(chatPageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const [days, setDays] = useState("30");
  const mutation = useMutation({
    mutationFn: () => api<{ deleted: number }>("POST", "/api/conversations/prune", { days: Number(days) }),
    onSuccess: ({ deleted }) => {
      toast.success(tr(chatPageMessages)("deleted", { count: deleted }));
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      onOpenChange(false);
    },
    onError: (error) => toast.error(error.message),
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogTitle>{t("cleanUpTitle")}</DialogTitle>
        <DialogDescription>{t("cleanUpDescription")}</DialogDescription>
        <div className="flex items-center gap-2 text-sm">
          {t.rich("olderThan", { days: <Input type="number" min={1} value={days} onChange={(e) => setDays(e.target.value)} className="w-24" /> })}
        </div>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {common("cancel")}
          </Button>
          <Button variant="destructive" onClick={() => mutation.mutate()} disabled={!(Number(days) >= 1) || mutation.isPending}>
            {common("delete")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function ThreadHeader({ title, sub, actions }: { title: string; sub?: React.ReactNode; actions?: React.ReactNode }) {
  const common = useT(commonMessages);
  return (
    <div className="flex shrink-0 items-center gap-2 border-b bg-background/80 px-2 backdrop-blur md:px-4">
      <div className="flex h-[3.25rem] min-w-0 flex-1 items-center gap-1 md:h-14">
        <Button variant="ghost" size="icon" className="md:hidden" asChild>
          <a href={href("chat")} aria-label={common("back")}>
            <ArrowLeft />
          </a>
        </Button>
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-semibold">{title}</div>
          {sub ? <div className="truncate text-xs text-muted-foreground">{sub}</div> : null}
        </div>
        {actions}
      </div>
    </div>
  );
}

const ORCHESTRATOR = "orchestrator";

function NewConversation({ talk }: { talk: boolean }) {
  const t = useT(chatPageMessages);
  const { data: me } = useMe();
  const queryClient = useQueryClient();
  const { data: agentList } = useQuery({
    queryKey: ["chat-agents"],
    queryFn: () => api<{ agents: ChatAgent[] }>("GET", "/api/chat/agents"),
  });
  const [agent, setAgent] = useState(ORCHESTRATOR);
  const chosen = agentList?.agents.find((a) => a.name === agent);
  const direct = agent !== ORCHESTRATOR;
  const voice = useVoiceAvailable();
  // "link": opened by its address, so without the tap that listening needs.
  const [talking, setTalking] = useState<"tap" | "link" | null>(null);
  useEffect(() => {
    if (talk) setTalking("link");
  }, [talk]);
  const start = async (text: string, images: string[], files: { data: string; name: string }[] = []) => {
    try {
      const { id } = await api<{ id: string }>("POST", "/api/conversations", {
        text,
        agent: direct ? agent : null,
        images: images.map((data) => ({ data })),
        files,
      });
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      go("chat", id);
      return true;
    } catch (error) {
      toast.error((error as Error).message);
      return false;
    }
  };
  return (
    <>
      {talking && voice && me?.chat ? (
        <VoiceMode
          agent={direct ? agent : null}
          autoStart={talking === "tap"}
          onClose={(id) => {
            setTalking(null);
            if (id) void queryClient.invalidateQueries({ queryKey: ["conversations"] });
            go("chat", id ?? "new");
          }}
        />
      ) : null}
      <ThreadHeader title={t("newConversation")} />
      <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center">
        <span className="flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground">
          <Sparkles className="size-6" />
        </span>
        <h2 className="text-lg font-semibold">{me ? t("howCanHelpName", { name: me.name }) : t("howCanHelp")}</h2>
        <p className="line-clamp-3 max-w-sm text-sm text-muted-foreground">
          {direct
            ? `${chosen?.description ?? ""} ${t("staysWith", { agent })}`
            : t("handsOver")}
        </p>
      </div>
      {me?.chat ? (
        <>
          <Composer
            onSend={start}
            images
            files
            transcribe={voice ? transcribe : undefined}
            onTalk={voice ? () => setTalking("tap") : undefined}
            autoFocus
            placeholder={direct ? t("messageAgent", { agent }) : undefined}
            toolbar={
              agentList && agentList.agents.length > 1 ? (
                <label
                  className={cn(
                    "relative inline-flex h-7 items-center gap-1 rounded-full border px-2.5 text-xs font-medium",
                    direct ? "border-primary bg-primary text-primary-foreground" : "text-muted-foreground",
                  )}
                >
                  <Bot className="size-3.5" />
                  {direct ? agent : t("anyAgent")}
                  <ChevronDown className="size-3" />
                  {/* The native picker: a wheel on a phone, a list on a desktop. */}
                  <select
                    aria-label={t("talkTo")}
                    value={agent}
                    onChange={(e) => setAgent(e.target.value)}
                    className="absolute inset-0 cursor-pointer opacity-0"
                  >
                    {agentList.agents.map((a) => (
                      <option key={a.name} value={a.name}>
                        {a.name === ORCHESTRATOR ? t("anyAgentDecides") : a.name}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null
            }
          />
          {me.ai_notice ? <AiNotice text={me.ai_notice === AI_NOTICE ? undefined : me.ai_notice} /> : null}
        </>
      ) : (
        <p className="p-4 text-center text-sm text-muted-foreground">
          {t.rich("needsWeb", { web: <code>web</code>, channels: <code>channels</code> })}
        </p>
      )}
    </>
  );
}

function Thread({ id }: { id: string }) {
  const t = useT(chatPageMessages);
  const { data: me } = useMe();
  const live = useLiveConversation(id);
  // "Approve all" covers only what the caller may answer and has not answered yet:
  // the approvals the console lists to them (as the menu's badge does).
  const { data: mine } = useQuery({
    queryKey: ["approvals"],
    queryFn: () => api<{ approvals: Approval[] }>("GET", "/api/approvals"),
    enabled: !!me?.approves,
  });
  const [batched, setBatched] = useState<Record<string, string>>({});
  const [tapped, setTapped] = useState<Set<string>>(new Set());
  const answerable = new Set((mine?.approvals ?? []).map((a) => a.id));
  const together = live.approvals.filter((a) => answerable.has(a.id) && !batched[a.id] && !tapped.has(a.id));
  const settle = (approvalId: string) => setTapped((s) => new Set(s).add(approvalId));
  const voice = useVoiceAvailable();
  const [talking, setTalking] = useState(false);
  const imageSource = useCallback(
    async (imageId: string) => `/api/conversations/${encodeURIComponent(id)}/images/${encodeURIComponent(imageId)}`,
    [id],
  );
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const scroller = useRef<HTMLDivElement>(null);
  const stuck = useRef(true); // following the bottom
  const [away, setAway] = useState(false); // scrolled up: offer the way back down

  useEffect(() => {
    const el = scroller.current;
    if (el && stuck.current) el.scrollTop = el.scrollHeight;
  }, [live.messages, live.streamed, live.steps, live.approvals]);

  const stop = async () => {
    try {
      await api("POST", `/api/conversations/${encodeURIComponent(id)}/stop`);
    } catch (error) {
      toast.error((error as Error).message);
    }
  };
  const toBottom = () => {
    const el = scroller.current;
    stuck.current = true;
    setAway(false);
    el?.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  };
  const send = async (text: string, images: string[], files: { data: string; name: string }[] = []) => {
    stuck.current = true;
    setAway(false);
    try {
      await api("POST", `/api/conversations/${encodeURIComponent(id)}/messages`, {
        text,
        images: images.map((data) => ({ data })),
        files,
      });
      return true;
    } catch (error) {
      toast.error((error as Error).message);
      return false;
    }
  };
  const remove = async () => {
    if (!(await confirm({ title: t("deleteTitle"), body: t("deleteBody"), action: tr(commonMessages)("delete"), destructive: true })))
      return;
    try {
      await api("DELETE", `/api/conversations/${encodeURIComponent(id)}`);
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      go("chat");
    } catch (error) {
      toast.error((error as Error).message);
    }
  };

  const c = live.conversation;
  if (live.error) return <ErrorBox error={live.error} />;
  const first = live.messages.find((m) => m.role === "user");
  const title = c?.title || first?.text.slice(0, 80) || t("conversation");
  const copyMarkdown = async () => {
    if (!c) return;
    try {
      await navigator.clipboard.writeText(conversationMarkdown(c, live.messages, { title, you: t("you"), image: t("image") }));
      toast.success(t("copiedMarkdown"));
    } catch {
      toast.error(t("copyFailed"));
    }
  };
  return (
    <>
      {talking ? <VoiceMode conversationId={id} autoStart onClose={() => setTalking(false)} /> : null}
      {c ? <PrintView conversation={c} messages={live.messages} title={title} /> : null}
      <ThreadHeader
        title={title}
        sub={c ? `${c.agent ? `${t("withAgent", { agent: c.agent })} · ` : ""}${c.channels.join(" · ")} · ${c.participants.join(", ")}` : undefined}
        actions={
          <>
            {c ? <ConversationGoal key={`goal-${c.id}`} id={c.id} goalId={c.goal_id} /> : null}
            {c ? <ShareButton key={c.id} id={c.id} teamIds={c.team_ids ?? []} /> : null}
            {c ? (
              <>
                <Button variant="ghost" size="icon" onClick={() => void copyMarkdown()} aria-label={t("copyMarkdown")} title={t("copyMarkdown")}>
                  <ClipboardCopy />
                </Button>
                <Button variant="ghost" size="icon" onClick={() => window.print()} aria-label={t("print")} title={t("printTitle")}>
                  <Printer />
                </Button>
              </>
            ) : null}
            <Button variant="ghost" size="icon" onClick={remove} aria-label={t("deleteConversation")}>
              <Trash2 />
            </Button>
          </>
        }
      />
      <div className="relative flex min-h-0 flex-1 flex-col">
      <div
        ref={scroller}
        className="flex-1 overflow-y-auto"
        onScroll={(e) => {
          const el = e.currentTarget;
          stuck.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
          if (away === stuck.current) setAway(!stuck.current);
        }}
      >
        <ImageSource.Provider value={imageSource}>
        <div className="mx-auto flex max-w-3xl flex-col gap-5 px-4 py-6 md:px-6">
          {!c ? <Loading /> : null}
          {live.messages.map((m, i) => (
            <div key={m.id} className="contents">
              <MessageView message={m} />
              {live.approvals
                .filter((a) => a.after === i + 1)
                .map((a) => (
                  <AskCard key={a.id} id={a.id} question={a.question} options={a.options} preview={a.preview} choices={a} answered={batched[a.id]} onAnswered={() => settle(a.id)} />
                ))}
            </div>
          ))}
          <ApproveAllBar
            approvals={together}
            onDone={(outcome) =>
              setBatched((b) => ({ ...b, ...Object.fromEntries(outcome.approved_ids.map((id) => [id, "Yes"])) }))
            }
          />
          {live.approvals
            .filter((a) => a.after > live.messages.length || a.after === 0)
            .map((a) => (
              <AskCard key={a.id} id={a.id} question={a.question} options={a.options} preview={a.preview} choices={a} answered={batched[a.id]} onAnswered={() => settle(a.id)} />
            ))}
          {live.steps.length ? <ActivityCard steps={live.steps} running={live.running} onStop={stop} /> : null}
          {live.streamed.trim() ? <StreamingView text={live.streamed} /> : null}
          {live.running && !live.steps.length && !live.streamed.trim() ? (
            <div className="flex gap-1 py-2" aria-label={t("working")}>
              {[0, 150, 300].map((delay) => (
                <span key={delay} className="size-2 animate-bounce rounded-full bg-muted-foreground/60" style={{ animationDelay: `${delay}ms` }} />
              ))}
            </div>
          ) : null}
        </div>
        </ImageSource.Provider>
      </div>
      {away ? (
        <Button variant="outline" size="sm" className="absolute bottom-3 left-1/2 -translate-x-1/2 rounded-full shadow-md" onClick={toBottom}>
          <ArrowDown /> {live.running ? t("jumpToLatest") : t("backToEnd")}
        </Button>
      ) : null}
      </div>
      {c?.writable ? (
        <>
          <Composer onSend={send} onStop={stop} busy={live.running} images files transcribe={voice ? transcribe : undefined} onTalk={voice ? () => setTalking(true) : undefined} />
          {me?.ai_notice ? <AiNotice text={me.ai_notice === AI_NOTICE ? undefined : me.ai_notice} /> : null}
        </>
      ) : null}
      {c && !c.writable ? (
        <div className="border-t p-3 text-center text-xs text-muted-foreground">
          <Badge variant="outline">{t("readOnly")}</Badge> {t("webNotEnabled")}
        </div>
      ) : null}
    </>
  );
}

/** Shares the conversation with teams of the caller's: their members see it, with its artifacts, and may write in it. */
function ShareButton({ id, teamIds }: { id: string; teamIds: string[] }) {
  const t = useT(chatPageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const { data: teams = [] } = useTeams();
  const [open, setOpen] = useState(false);
  const [shared, setShared] = useState(teamIds);
  const [chosen, setChosen] = useState(new Set(teamIds));
  const [busy, setBusy] = useState(false);
  // Teams it is shared with that the caller is not in stay as they are, and are listed by id.
  const others = shared.filter((t) => !teams.some((x) => x.id === t));
  if (!teams.length && !shared.length) return null;
  const save = async () => {
    setBusy(true);
    try {
      const result = await api<{ team_ids: string[] }>("PUT", `/api/conversations/${encodeURIComponent(id)}/teams`, { team_ids: [...chosen] });
      setShared(result.team_ids);
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
      toast.success(result.team_ids.length ? tr(chatPageMessages)("shared") : tr(chatPageMessages)("noLongerShared"));
      setOpen(false);
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <Button
        variant="ghost"
        size="icon"
        className={cn(shared.length && "text-primary")}
        onClick={() => {
          setChosen(new Set(shared));
          setOpen(true);
        }}
        aria-label={t("shareWithTeam")}
        title={shared.length ? t("sharedWithTeam") : t("shareWithTeam")}
      >
        <UsersRound />
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md">
          <DialogTitle>{t("shareWithTeam")}</DialogTitle>
          <DialogDescription>{t("shareDescription")}</DialogDescription>
          <div>
            {teams.map((team) => (
              <CheckRow
                key={team.id}
                label={team.name}
                hint={team.members.map((m) => m.name).join(", ") || undefined}
                checked={chosen.has(team.id)}
                onChange={(on) => {
                  const next = new Set(chosen);
                  if (on) next.add(team.id);
                  else next.delete(team.id);
                  setChosen(next);
                }}
              />
            ))}
            {others.map((other) => (
              <CheckRow
                key={other}
                label={other}
                hint={t("notYourTeam")}
                checked={chosen.has(other)}
                onChange={(on) => {
                  const next = new Set(chosen);
                  if (on) next.add(other);
                  else next.delete(other);
                  setChosen(next);
                }}
              />
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setOpen(false)}>
              {common("cancel")}
            </Button>
            <Button onClick={() => void save()} disabled={busy}>
              {common("save")}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
