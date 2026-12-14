import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, FileText, History, Loader2, LogIn, LogOut, Plus, Sparkles } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { AiNotice } from "@/components/ai-notice";
import { ErrorBox } from "@/components/page";
import { Button } from "@/components/ui/button";
import { locale, useT } from "@/i18n/i18n";
import { embedAppMessages } from "@/i18n/messages/embed-app";
import type { ArtifactRef, ConversationSummary } from "@/lib/api";
import { Composer } from "@/pages/chat/composer";
import { ApprovalFileSource } from "@/pages/chat/approval-preview";
import { ActivityCard, AskCard, ImageSource, MessageView, StreamingView } from "@/pages/chat/message-views";
import { type LiveApproval, useLiveConversation } from "@/pages/chat/use-live-conversation";
import {
  EMBED,
  embedApi,
  embedBlob,
  embedBlobUrl,
  embedSource,
  embedTranscribe,
  type EmbedInfo,
  type Handoff,
  hasToken,
  onSignedOut,
  setToken,
} from "./embed-api";
import { usePageContext } from "./page-context";

// Always shown to visitors (EU AI Act, Art. 50(1)): not configurable, since an
// embed's title and greeting can say anything. The text is `notice` in embedAppMessages.
const CURRENT_KEY = `aios-embed-conversation:${EMBED}`;

function storedConversation(): string | null {
  try {
    return sessionStorage.getItem(CURRENT_KEY);
  } catch {
    return null;
  }
}

function keepConversation(id: string | null) {
  try {
    if (id) sessionStorage.setItem(CURRENT_KEY, id);
    else sessionStorage.removeItem(CURRENT_KEY);
  } catch {
    // Forgotten when the frame reloads; the list still has it.
  }
}

/** The chat in a frame on another site's page: one agent, signed in through a
 * console window of its own. */
export function EmbedApp() {
  const info = useQuery({ queryKey: ["embed-info"], queryFn: () => embedApi<EmbedInfo>("GET", "/info"), retry: false });
  const [signedIn, setSignedIn] = useState(hasToken);
  useEffect(() => onSignedOut(() => setSignedIn(false)), []);
  const page = usePageContext(info.data?.allowed_origins);
  useEmbedTheme(info.data?.appearance);
  if (info.error) return <Centered><ErrorBox error={info.error} /></Centered>;
  if (!info.data) return <Centered><Loader2 className="size-5 animate-spin" /></Centered>;
  const anonymous = info.data.access === "anonymous";
  if (!signedIn && anonymous) return <Visit onSignedIn={() => setSignedIn(true)} />;
  if (!signedIn) return <SignIn info={info.data} onSignedIn={() => setSignedIn(true)} />;
  return <Chat info={info.data} page={page} anonymous={anonymous} />;
}

/** An anonymous embed: a guest session, fetched by itself (again when it ends). */
function Visit({ onSignedIn }: { onSignedIn: () => void }) {
  const [error, setError] = useState<unknown>(null);
  const done = useRef(onSignedIn);
  done.current = onSignedIn;
  useEffect(() => {
    embedApi<{ token: string }>("POST", "/guest")
      .then(({ token }) => {
        setToken(token);
        done.current();
      })
      .catch(setError);
  }, []);
  if (error) return <Centered><ErrorBox error={error} /></Centered>;
  return <Centered><Loader2 className="size-5 animate-spin" /></Centered>;
}

/** The embed's colours, not the console's: set on <html> like the console's theme. */
function useEmbedTheme(appearance: EmbedInfo["appearance"] | undefined) {
  useEffect(() => {
    if (!appearance) return;
    const root = document.documentElement;
    const dark = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      root.classList.toggle("dark", appearance.mode === "dark" || (appearance.mode === "system" && dark.matches));
      [...root.classList].filter((c) => c.startsWith("theme-")).forEach((c) => root.classList.remove(c));
      root.classList.add(`theme-${appearance.accent}`);
    };
    apply();
    dark.addEventListener("change", apply);
    return () => dark.removeEventListener("change", apply);
  }, [appearance]);
}

function Centered({ children }: { children: React.ReactNode }) {
  return <div className="flex h-dvh items-center justify-center p-4 text-center">{children}</div>;
}

/** Starts a handoff, opens the console to confirm it, and waits for the token. */
function SignIn({ info, onSignedIn }: { info: EmbedInfo; onSignedIn: () => void }) {
  const t = useT(embedAppMessages);
  const [handoff, setHandoff] = useState<Handoff | null>(null);
  const [blocked, setBlocked] = useState(false);
  const windowRef = useRef<Window | null>(null);
  const done = useRef(onSignedIn);
  done.current = onSignedIn;

  const start = async () => {
    // Opened at once, inside the click, or the browser blocks it; the address follows.
    const opened = window.open("about:blank", "aios-sign-in", "popup,width=480,height=680");
    setBlocked(!opened);
    try {
      const started = await embedApi<Handoff>("POST", "/handoffs");
      setHandoff(started);
      const url = `/#/connect/${encodeURIComponent(EMBED)}/${encodeURIComponent(started.id)}`;
      if (opened) {
        opened.location.href = url;
        windowRef.current = opened;
      }
    } catch (error) {
      opened?.close();
      toast.error((error as Error).message);
    }
  };

  useEffect(() => {
    if (!handoff) return;
    let stopped = false;
    const poll = async () => {
      while (!stopped && Date.now() < Date.parse(handoff.expires_at)) {
        try {
          const response = await fetch(`/embed/${encodeURIComponent(EMBED)}/handoffs/${encodeURIComponent(handoff.id)}`, {
            headers: { "X-Handoff-Secret": handoff.secret },
            credentials: "omit",
          });
          if (response.status === 200) {
            const { token } = (await response.json()) as { token: string };
            setToken(token);
            windowRef.current?.close();
            done.current();
            return;
          }
          if (response.status !== 202) break;
        } catch {
          // Try again shortly.
        }
        await new Promise((resolve) => setTimeout(resolve, 1500));
      }
      if (!stopped) setHandoff(null);
    };
    void poll();
    return () => {
      stopped = true;
    };
  }, [handoff]);

  const link = handoff ? `/#/connect/${encodeURIComponent(EMBED)}/${encodeURIComponent(handoff.id)}` : null;
  return (
    <Centered>
      <div className="max-w-xs space-y-4">
        <span className="mx-auto flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground">
          <Sparkles className="size-6" />
        </span>
        <h1 className="text-lg font-semibold">{info.title}</h1>
        {info.greeting ? <p className="text-sm text-muted-foreground">{info.greeting}</p> : null}
        <p className="max-w-sm text-xs text-muted-foreground">{t("notice")}</p>
        {handoff ? (
          <div className="space-y-3">
            <p className="text-sm text-muted-foreground">{t("typeCode")}</p>
            <div className="font-mono text-2xl tracking-[0.3em]">{handoff.code}</div>
            {blocked && link ? (
              <Button asChild variant="outline" size="sm">
                <a href={link} target="_blank" rel="opener">
                  <ExternalLink /> {t("openWindow")}
                </a>
              </Button>
            ) : null}
            <p className="flex items-center justify-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="size-3.5 animate-spin" /> {t("waiting")}
            </p>
          </div>
        ) : (
          <Button onClick={start}>
            <LogIn /> {t("signIn")}
          </Button>
        )}
      </div>
    </Centered>
  );
}

function Chat({ info, page, anonymous }: { info: EmbedInfo; page: Record<string, unknown>; anonymous: boolean }) {
  const t = useT(embedAppMessages);
  const queryClient = useQueryClient();
  const [current, setCurrent] = useState<string | null>(storedConversation);
  const [listing, setListing] = useState(false);
  const choose = (id: string | null) => {
    keepConversation(id);
    setCurrent(id);
    setListing(false);
  };
  const voice = useQuery({
    queryKey: ["embed-voice"],
    queryFn: () => embedApi<{ available: boolean }>("GET", "/voice"),
    enabled: info.voice,
    retry: false,
    staleTime: 5 * 60_000,
  });
  const transcribe = info.voice && voice.data?.available ? embedTranscribe : undefined;
  const start = async (text: string, images: string[]) => {
    try {
      const { id } = await embedApi<{ id: string }>("POST", "/conversations", {
        text,
        page,
        images: images.map((data) => ({ data })),
      });
      choose(id);
      void queryClient.invalidateQueries({ queryKey: ["embed-conversations"] });
      return true;
    } catch (error) {
      toast.error((error as Error).message);
      return false;
    }
  };
  const signOut = async () => {
    try {
      await embedApi("POST", "/logout");
    } catch {
      // Signed out either way.
    }
    keepConversation(null);
    setToken(null);
  };
  return (
    <div className="relative flex h-dvh flex-col">
      <header
        className={
          info.appearance.show_header
            ? "flex shrink-0 items-center gap-1 border-b px-3 py-2"
            : "absolute right-2 top-2 z-10 flex items-center gap-1 rounded-full bg-background/80 backdrop-blur"
        }
      >
        {info.appearance.show_header ? <span className="min-w-0 flex-1 truncate font-semibold">{info.title}</span> : null}
        <Button variant="ghost" size="icon-sm" title={t("conversations")} onClick={() => setListing(!listing)}>
          <History />
        </Button>
        <Button variant="ghost" size="icon-sm" title={t("newConversation")} onClick={() => choose(null)}>
          <Plus />
        </Button>
        {anonymous ? null : (
          <Button variant="ghost" size="icon-sm" title={t("signOut")} onClick={signOut}>
            <LogOut />
          </Button>
        )}
      </header>
      {listing ? (
        <ConversationList current={current} onChoose={choose} />
      ) : current ? (
        <Thread
          id={current}
          onGone={() => choose(null)}
          anonymous={anonymous}
          placeholder={info.appearance.placeholder || undefined}
          images={info.images}
          transcribe={transcribe}
        />
      ) : null}
      {!listing && current ? <AiNotice text={t("notice")} /> : null}
      {listing || current ? null : (
        <>
          <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center">
            <span className="flex size-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground">
              <Sparkles className="size-6" />
            </span>
            <p className="max-w-sm text-sm text-muted-foreground">{info.greeting || t("ask", { title: info.title })}</p>
            <p className="max-w-sm text-xs text-muted-foreground">{t("notice")}</p>
          </div>
          <Composer
            onSend={start}
            autoFocus
            placeholder={info.appearance.placeholder || undefined}
            images={info.images}
            transcribe={transcribe}
          />
        </>
      )}
    </div>
  );
}

function ConversationList({ current, onChoose }: { current: string | null; onChoose: (id: string) => void }) {
  const t = useT(embedAppMessages);
  const list = useQuery({
    queryKey: ["embed-conversations"],
    queryFn: () => embedApi<{ conversations: ConversationSummary[] }>("GET", "/conversations"),
  });
  if (list.error) return <ErrorBox error={list.error} />;
  if (!list.data) return <Centered><Loader2 className="size-5 animate-spin" /></Centered>;
  if (!list.data.conversations.length) return <Centered><p className="text-sm text-muted-foreground">{t("noConversations")}</p></Centered>;
  return (
    <ul className="flex-1 divide-y overflow-y-auto">
      {list.data.conversations.map((c) => (
        <li key={c.id}>
          <button
            className={`w-full px-4 py-3 text-left hover:bg-muted/50 ${c.id === current ? "bg-muted/60" : ""}`}
            onClick={() => onChoose(c.id)}
          >
            <div className="truncate text-sm font-medium">{c.title || c.preview || t("conversation")}</div>
            <div className="text-xs text-muted-foreground">{new Date(c.last_at ?? c.updated_at).toLocaleString(locale())}</div>
          </button>
        </li>
      ))}
    </ul>
  );
}

function Thread({
  id,
  onGone,
  anonymous,
  placeholder,
  images,
  transcribe,
}: {
  id: string;
  onGone: () => void;
  anonymous: boolean;
  placeholder?: string;
  images: boolean;
  transcribe?: (audio: Blob) => Promise<string>;
}) {
  const t = useT(embedAppMessages);
  const live = useLiveConversation(id, embedSource);
  const imageSource = useCallback(
    (imageId: string) => embedBlobUrl(`/conversations/${encodeURIComponent(id)}/images/${encodeURIComponent(imageId)}`),
    [id],
  );
  const approvalFile = useCallback(
    (approvalId: string, ref: string) =>
      embedBlob(`/approvals/${encodeURIComponent(approvalId)}/file?ref=${encodeURIComponent(ref)}`),
    [],
  );
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = scroller.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [live.messages, live.streamed, live.steps, live.approvals]);
  useEffect(() => {
    if ((live.error as { status?: number } | null)?.status === 404) onGone();
  }, [live.error, onGone]);

  const path = `/conversations/${encodeURIComponent(id)}`;
  const stop = async () => {
    try {
      await embedApi("POST", `${path}/stop`);
    } catch (error) {
      toast.error((error as Error).message);
    }
  };
  const send = async (text: string, images: string[]) => {
    try {
      await embedApi("POST", `${path}/messages`, { text, images: images.map((data) => ({ data })) });
      return true;
    } catch (error) {
      toast.error((error as Error).message);
      return false;
    }
  };
  const ask = (a: LiveApproval) =>
    // A visitor answers nothing: an administrator may, in the console, or it is refused when it times out.
    anonymous ? (
      <div key={a.id} className="rounded-xl border border-warning/60 bg-warning/5 p-3 text-sm text-muted-foreground">
        {t("waitingForAdmin")}
      </div>
    ) : (
    <AskCard
      key={a.id}
      id={a.id}
      question={a.question}
      options={a.options}
      preview={a.preview}
      send={(answer) => embedApi("POST", `/approvals/${encodeURIComponent(a.id)}`, { answer })}
    />
    );
  if (live.error) return <ErrorBox error={live.error} />;
  return (
    <>
      <div ref={scroller} className="flex-1 overflow-y-auto">
        <ImageSource.Provider value={imageSource}>
        <ApprovalFileSource.Provider value={approvalFile}>
        <div className="mx-auto flex max-w-3xl flex-col gap-5 px-4 py-6">
          {!live.conversation ? <Loader2 className="size-5 animate-spin" /> : null}
          {live.messages.map((m, i) => (
            <div key={m.id} className="contents">
              {m.role === "artifact" && m.artifact ? <ArtifactLink artifact={m.artifact} /> : <MessageView message={{ ...m, channel: "" }} />}
              {live.approvals.filter((a) => a.after === i + 1).map(ask)}
            </div>
          ))}
          {live.approvals.filter((a) => a.after > live.messages.length || a.after === 0).map(ask)}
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
        </ApprovalFileSource.Provider>
        </ImageSource.Provider>
      </div>
      {live.conversation?.writable ? (
        <Composer onSend={send} onStop={stop} busy={live.running} placeholder={placeholder} images={images} transcribe={transcribe} />
      ) : null}
    </>
  );
}

/** A document the agent made. The frame cannot show it (it is read with the
 * console's sign-in), so it opens in the console, in a tab of its own. */
function ArtifactLink({ artifact }: { artifact: ArtifactRef }) {
  return (
    <a
      href={`/api/artifacts/${encodeURIComponent(artifact.id)}`}
      target="_blank"
      rel="noopener noreferrer"
      className="flex w-fit max-w-full items-center gap-2 rounded-xl border bg-muted/40 px-3 py-2 text-sm hover:bg-muted"
    >
      <FileText className="size-4 shrink-0 text-muted-foreground" />
      <span className="truncate font-medium">{artifact.title}</span>
      <ExternalLink className="size-3.5 shrink-0 text-muted-foreground" />
    </a>
  );
}
