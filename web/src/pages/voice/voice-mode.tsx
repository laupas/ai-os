import { useQuery } from "@tanstack/react-query";
import { Loader2, Mic, MicOff, Settings2, Volume2, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "@/components/ui/button";
import { api, type Conversation, type ConversationEvent, type Message } from "@/lib/api";
import { transcribe } from "@/lib/transcribe";
import type { VoiceStatus } from "@/lib/synthesize";
import { cn } from "@/lib/utils";
import { Markdown } from "@/pages/chat/markdown";
import { AskCard } from "@/pages/chat/message-views";
import { matchOption } from "@/pages/voice/option-matcher";
import { Speaker, SPEEDS } from "@/pages/voice/speaker";
import { language, locale, tr, useT } from "@/i18n/i18n";
import { LANGUAGES, nativeName, type Language } from "@/i18n/languages";
import { commonMessages } from "@/i18n/messages/common";
import { voicePageMessages } from "@/i18n/messages/voice-page";
import { VoiceListener, type ListenerStats } from "@/pages/voice/voice-listener";

type Phase = "off" | "starting" | "listening" | "hearing" | "transcribing" | "thinking" | "speaking" | "answering";

interface Entry {
  role: "user" | "assistant";
  text: string;
}

interface Ask {
  id: string;
  question: string;
  options: string[];
  voiceAnswerable: boolean;
  answered?: string;
}

/** What a transcription service makes of silence or a cough, in the console's languages. */
const NOISE =
  /^(untertitel.*|vielen dank\.?|vielen dank fürs zuschauen\.?|thank you\.?|thanks for watching\.?|you\.?|sous-titr.*|merci d'avoir regardé.*|sottotitoli.*|grazie per la visione.*|napisy.*|dziękuję za (uwagę|obejrzenie).*|\W*)$/i;
/** Said to cut ai-os off, not to tell it anything. */
const STOP =
  /^\W*(stopp?|halt|ruhe|okay|ok|danke|schon gut|stop it|that's enough|arrête|arrete|ça suffit|ca suffit|merci|basta|fermati|ferma|grazie|dość|dosc|przestań|przestan|dzięki|dzieki|dziękuję)\W*$/i;
/** Polite noise, and what a transcription makes of a cough. It cuts off ai-os talking,
 * but must not end work the user is waiting for. */
const ACKNOWLEDGED = /^\W*(okay|ok|danke|schon gut|merci|grazie|dzięki|dzieki|dziękuję)\W*$/i;
/** "Stopp, what about tomorrow?": the command is what follows. */
const LEADING_STOP = /^\W*(stopp?|halt|arrête|arrete|basta)\b[\s,.!?:;-]*/i;
/** A sentence is complete once whitespace follows its end. */
const SENTENCE_END = /[.!?…:](?=\s)|\n/g;

type StatusKey = Extract<keyof (typeof voicePageMessages)["en"], `label${string}` | `hint${string}`>;

/** What is happening, and what the user can do about it. */
const STATUS: Record<Phase, [StatusKey, StatusKey | null]> = {
  off: ["labelOff", "hintOff"],
  starting: ["labelStarting", "hintStarting"],
  listening: ["labelListening", "hintListening"],
  hearing: ["labelHearing", "hintHearing"],
  transcribing: ["labelTranscribing", null],
  thinking: ["labelThinking", "hintThinking"],
  speaking: ["labelSpeaking", "hintSpeaking"],
  answering: ["labelAnswering", "hintAnswering"],
};
/** How long a passing remark ("only a noise") stays. */
const NOTE_MS = 4000;
/** A wait shorter than this is not counted out loud. */
const SHOW_SECONDS_FROM = 3;

/** A greeting in each language, for trying a voice out: in the voice's language, not the console's. */
const SAMPLES: Record<Language, string> = {
  en: "Hello, I am ai-os.",
  de: "Hallo, ich bin ai-os.",
  fr: "Bonjour, je suis ai-os.",
  it: "Ciao, sono ai-os.",
  pl: "Cześć, jestem ai-os.",
};

const wordsOf = (text: string) => text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];

/** Whether the microphone only heard ai-os's own voice: three words or more, as it said them. */
function isEcho(heard: string, reply: string): boolean {
  const words = wordsOf(heard);
  return words.length >= 3 && ` ${wordsOf(reply).join(" ")} `.includes(` ${words.join(" ")} `);
}

/** "A, B or C" in the console's language. */
function either(options: string[]): string {
  return new Intl.ListFormat(locale(), { type: "disjunction" }).format(options);
}

/** The question as it is read out: options it does not name are added, and a
 * permission says that it needs a tap. Spoken in the console's language, the one
 * agents answer in. */
function spokenQuestion(ask: Ask): string {
  const t = tr(voicePageMessages);
  if (!ask.voiceAnswerable) return t("needApproval", { question: ask.question });
  const named = ask.options.every((o) => ask.question.toLowerCase().includes(o.toLowerCase()));
  if (named) return ask.question;
  return t("withOptions", { question: ask.question, options: either(ask.options) });
}

/** Talking with ai-os hands-free: listen, transcribe, answer, read the answer aloud,
 * listen again. Speaking up while it talks or works cuts it off: "stopp" alone
 * just stops it, anything else stops it and becomes the next message. An agent's
 * question is read out and may be answered by voice; permission for a tool is read
 * out but waits for a tap.
 *
 * Lies over the chat it was opened from and carries that conversation on, or starts
 * one with the first thing said. What was said is in the chat once it closes. Open it
 * from a tap: it listens at once, and browsers want a tap for audio. */
export function VoiceMode({
  conversationId: existing = null,
  title,
  history,
  agent = null,
  onClose,
}: {
  conversationId?: string | null;
  /** The chat's name and what was said in it so far, so it is seen to go on. */
  title?: string;
  history?: Message[];
  /** Who a new conversation is with; null for the orchestrator. */
  agent?: string | null;
  /** Told the conversation, if there is one by then. */
  onClose: (conversationId: string | null) => void;
}) {
  const t = useT(voicePageMessages);
  const common = useT(commonMessages);
  const { data: status, error: statusError } = useQuery({
    queryKey: ["voice"],
    queryFn: () => api<VoiceStatus>("GET", "/api/voice"),
  });
  const [serverVoice, setServerVoice] = useState<string | null>(null);
  const [phase, setPhaseState] = useState<Phase>("off");
  const [level, setLevel] = useState(0);
  const [entries, setEntries] = useState<Entry[]>(() =>
    (history ?? []).flatMap((m) => (m.role === "user" || m.role === "assistant" ? [{ role: m.role, text: m.text }] : [])),
  );
  const [streamed, setStreamed] = useState("");
  const [step, setStep] = useState<string | null>(null);
  const [asks, setAsks] = useState<Ask[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(existing);
  const [sounding, setSounding] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [showVoices, setShowVoices] = useState(false);

  const listener = useRef<VoiceListener | null>(null);
  const speaker = useRef(new Speaker());
  const phaseRef = useRef<Phase>("off");
  const idRef = useRef<string | null>(existing);
  const closed = useRef(false);
  // The reply being written: what has arrived since the last restart, how much of
  // it is already queued for speaking, and whether the user cut it off.
  const reply = useRef({ segment: "", spoken: 0, muted: false });
  // Whether a turn is still running, and how many "Stopped." replies of turns
  // cut off by a new message are still to come (and to be ignored).
  const turnRunning = useRef(false);
  const stoppedReplies = useRef(0);
  // Whether the user still waits for a reply, or for the end of it being read; whether
  // all of it has arrived; and what arrived while someone seemed to be talking.
  const replying = useRef(false);
  const complete = useRef(false);
  const held = useRef<string[]>([]);
  // Whether that talking paused ai-os's voice, which goes on if it was only noise.
  const interrupted = useRef(false);
  // To find a reply whose event was lost: what was sent, and the replies taken.
  const sent = useRef("");
  const taken = useRef(new Set<string>((history ?? []).map((m) => m.id)));
  // The question the turn is waiting for, if any.
  const pendingAsk = useRef<Ask | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const setPhase = useCallback((next: Phase) => {
    phaseRef.current = next;
    setPhaseState(next);
  }, []);

  const inTurn = () => phaseRef.current === "thinking" || phaseRef.current === "speaking";

  const listen = useCallback(() => {
    replying.current = false;
    held.current = [];
    setPhase("listening");
    listener.current?.listen();
  }, [setPhase]);

  const speak = useCallback(
    (text: string) => {
      if (reply.current.muted || !text.trim()) return;
      if (replying.current && (phaseRef.current === "hearing" || phaseRef.current === "transcribing")) {
        held.current.push(text);
        return;
      }
      if (!inTurn()) return;
      speaker.current.say(text);
      setPhase("speaking");
      listener.current?.listen("interrupt");
    },
    [setPhase],
  );

  const listenWhenRead = useCallback(() => {
    speaker.current.whenIdle(() => inTurn() && listen());
  }, [listen]);

  /** It was only noise: back to what ai-os was doing. */
  const carryOn = useCallback(() => {
    if (!replying.current) return listen();
    setPhase(interrupted.current ? "speaking" : "thinking");
    listener.current?.listen(interrupted.current ? "interrupt" : "normal");
    if (interrupted.current) speaker.current.resume();
    held.current.splice(0).forEach(speak);
    if (complete.current) listenWhenRead();
  }, [listen, listenWhenRead, setPhase, speak]);

  /** Says something now, whatever the reply's state, and then listens in `next`. */
  const sayThen = useCallback(
    (text: string, next: Phase) => {
      speaker.current.resume();
      speaker.current.say(text, language());
      setPhase("speaking");
      listener.current?.listen("interrupt");
      speaker.current.whenIdle(() => {
        setPhase(next);
        listener.current?.listen();
      });
    },
    [setPhase],
  );

  /** The question is answered, by voice or by tap; the turn carries on. */
  const answered = useCallback(
    (ask: Ask, option: string) => {
      setAsks((all) => all.map((a) => (a.id === ask.id ? { ...a, answered: option } : a)));
      if (pendingAsk.current?.id !== ask.id) return;
      pendingAsk.current = null;
      reply.current.muted = false;
      speaker.current.cancel();
      setPhase("thinking");
      listener.current?.listen();
    },
    [setPhase],
  );

  const answerByVoice = useCallback(
    async (ask: Ask, text: string) => {
      const say = tr(voicePageMessages);
      if (!ask.voiceAnswerable) return sayThen(say("tapThisOne"), "thinking");
      const option = matchOption(text, ask.options, ask.question);
      if (option === null) return sayThen(say("notUnderstood", { options: either(ask.options) }), "answering");
      try {
        await api("POST", `/api/approvals/${encodeURIComponent(ask.id)}`, { answer: option, voice: true });
        answered(ask, option);
      } catch (e) {
        setError((e as Error).message);
        pendingAsk.current = null;
        setPhase("thinking");
        listener.current?.listen();
      }
    },
    [answered, sayThen, setPhase],
  );

  const speakFinishedSentences = useCallback(() => {
    const r = reply.current;
    const last = [...r.segment.slice(r.spoken).matchAll(SENTENCE_END)].at(-1);
    if (last?.index === undefined) return;
    const end = r.spoken + last.index + last[0].length;
    speak(r.segment.slice(r.spoken, end));
    r.spoken = end;
  }, [speak]);

  /** Stops the running turn quietly, before what was said next takes over. */
  const stopTurn = useCallback(async () => {
    if (!turnRunning.current || idRef.current === null) return;
    turnRunning.current = false;
    // Counted before asking: the "Stopped." may be here before the answer to this is.
    stoppedReplies.current += 1;
    let stopped = false;
    try {
      ({ stopped } = await api<{ stopped: boolean }>("POST", `/api/conversations/${encodeURIComponent(idRef.current)}/stop`));
    } catch {
      // the turn ends on its own; its reply is then just not spoken
    }
    if (!stopped) stoppedReplies.current = Math.max(0, stoppedReplies.current - 1);
  }, []);

  const send = useCallback(
    async (text: string) => {
      turnRunning.current = true;
      replying.current = true;
      setNote(null);
      setSounding(false);
      setSeconds(0);
      complete.current = false;
      held.current = [];
      sent.current = text;
      setError(null);
      setEntries((e) => [...e, { role: "user", text }]);
      reply.current = { segment: "", spoken: 0, muted: false };
      speaker.current.beginReply();
      setPhase("thinking");
      try {
        if (idRef.current === null) {
          const { id } = await api<{ id: string }>("POST", "/api/conversations", { text, voice: true, agent });
          idRef.current = id;
          setConversationId(id);
        } else {
          await api("POST", `/api/conversations/${encodeURIComponent(idRef.current)}/messages`, { text, voice: true });
        }
        listener.current?.listen(); // "stopp" or the next message while it works
      } catch (e) {
        setError((e as Error).message);
        listen();
      }
    },
    [agent, listen, setPhase],
  );

  const heard = useCallback(
    async (audio: Blob) => {
      setPhase("transcribing");
      try {
        const text = await transcribe(audio);
        if (closed.current) return;
        const ask = pendingAsk.current;
        const noise =
          NOISE.test(text) ||
          (interrupted.current && isEcho(text, ask ? spokenQuestion(ask) : reply.current.segment)) ||
          (!ask && replying.current && !interrupted.current && ACKNOWLEDGED.test(text));
        if (noise) {
          setNote(tr(voicePageMessages)(replying.current || ask ? "noteNoise" : "noteNothing"));
          if (ask) {
            if (interrupted.current) {
              setPhase("speaking");
              listener.current?.listen("interrupt");
              return speaker.current.resume();
            }
            setPhase(ask.voiceAnswerable ? "answering" : "thinking");
            return listener.current?.listen();
          }
          return carryOn();
        }
        speaker.current.cancel();
        if (ask && !STOP.test(text)) return await answerByVoice(ask, text);
        pendingAsk.current = null;
        await stopTurn();
        if (STOP.test(text)) {
          setNote(tr(voicePageMessages)("noteStopped"));
          return listen();
        }
        await send(text.replace(LEADING_STOP, "") || text);
      } catch (e) {
        setError((e as Error).message);
        carryOn(); // what was said is lost, not the answer being waited for
      }
    },
    [answerByVoice, carryOn, listen, send, setPhase, stopTurn],
  );

  /** A reply is complete: reads what was not read yet, then listens again. */
  const finished = useCallback(
    (message: Message) => {
      if (taken.current.has(message.id)) return;
      taken.current.add(message.id);
      setEntries((e) => [...e, { role: "assistant", text: message.text }]);
      if (stoppedReplies.current > 0) {
        stoppedReplies.current -= 1;
        return;
      }
      const r = reply.current;
      turnRunning.current = false;
      complete.current = true;
      const said = r.segment.slice(0, r.spoken);
      const rest = message.text.startsWith(said) ? message.text.slice(r.spoken) : r.spoken === 0 ? message.text : "";
      r.segment = message.text;
      r.spoken = message.text.length;
      speak(rest);
      setStreamed("");
      setStep(null);
      if (inTurn()) listenWhenRead();
    },
    [listenWhenRead, speak],
  );

  // The conversation's events: the reply as it is written, steps, approvals, the end.
  useEffect(() => {
    if (!conversationId) return;
    const source = new EventSource(`/api/conversations/${encodeURIComponent(conversationId)}/events`);
    // A phone drops the stream now and then, and events sent meanwhile are lost. So the
    // history is asked on every connection whether the awaited reply is there already.
    source.onopen = async () => {
      if (!turnRunning.current) return;
      try {
        const { messages } = await api<Conversation>("GET", `/api/conversations/${encodeURIComponent(conversationId)}`);
        const asked = messages.map((m) => m.role).lastIndexOf("user");
        const answer = messages.slice(asked + 1).findLast((m) => m.role === "assistant");
        if (turnRunning.current && answer && stoppedReplies.current === 0 && messages[asked]?.text === sent.current) finished(answer);
      } catch {
        // the next connection asks again
      }
    };
    source.onmessage = (raw) => {
      const event = JSON.parse(raw.data) as ConversationEvent;
      const r = reply.current;
      if (event.kind === "delta") {
        r.segment = event.restart ? event.text : r.segment + event.text;
        if (event.restart) r.spoken = 0;
        setStreamed(r.segment);
        speakFinishedSentences();
      } else if (event.kind === "progress") {
        setStep(event.text);
      } else if (event.kind === "approval" && event.approval_id) {
        const ask: Ask = {
          id: event.approval_id,
          question: event.text,
          options: event.options,
          voiceAnswerable: event.voice_answerable,
        };
        setAsks((a) => (a.some((x) => x.id === ask.id) ? a : [...a, ask]));
        if (phaseRef.current !== "off") {
          pendingAsk.current = ask;
          sayThen(spokenQuestion(ask), ask.voiceAnswerable ? "answering" : "thinking");
        }
      } else if (event.kind === "message" && event.message?.role === "assistant") {
        finished(event.message);
      }
    };
    return () => source.close();
  }, [conversationId, finished, sayThen, speakFinishedSentences]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [entries, streamed, asks]);

  // The server voice to speak with: the one this browser remembers, else the default
  // an administrator chose; null when no server voice is set up, so the browser's own
  // voices read the reply instead.
  useEffect(() => {
    if (!status) return;
    setServerVoice(status.speech ? Speaker.serverVoiceChoice(status.voice) : null);
  }, [status]);
  useEffect(() => {
    speaker.current.useServerVoice(serverVoice);
  }, [serverVoice]);

  const start = async () => {
    if (listener.current) return; // the browser is still asking for the microphone
    setError(null);
    speaker.current.onProblem = (error) => setError(tr(voicePageMessages)("voiceFailed", { error }));
    speaker.current.onSound = () => setSounding(true);
    speaker.current.unlock();
    setPhase("starting");
    const l = new VoiceListener({
      onLevel: setLevel,
      onSpeech: () => {
        interrupted.current = phaseRef.current === "speaking";
        if (interrupted.current) speaker.current.pause();
        setPhase("hearing");
      },
      onUtterance: (audio) => void heard(audio),
    });
    listener.current = l;
    try {
      await l.open();
      if (listener.current !== l) return;
      speaker.current.playThrough(l.audio);
      listen();
    } catch (e) {
      l.close();
      if (listener.current !== l) return;
      listener.current = null;
      setPhase("off");
      setError(tr(voicePageMessages)("noMicrophone", { error: (e as Error).message }));
    }
  };

  /** Cuts the reply off and listens. The turn carries on until what is said next
   * turns out to be more than noise. */
  const interrupt = () => {
    reply.current.muted = true;
    speaker.current.cancel();
    listen();
  };

  const close = () => onClose(idRef.current);
  // How long the answer has been worked on: a long wait should not look like a dead one.
  useEffect(() => {
    if (phase !== "thinking") return;
    const timer = window.setInterval(() => setSeconds((n) => n + 1), 1000);
    return () => window.clearInterval(timer);
  }, [phase]);
  useEffect(() => {
    if (!note) return;
    const timer = window.setTimeout(() => setNote(null), NOTE_MS);
    return () => window.clearTimeout(timer);
  }, [note]);
  const latest = useRef({ start, close });
  latest.current = { start, close };
  useEffect(() => {
    const voice = speaker.current;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") latest.current.close();
    };
    closed.current = false;
    window.addEventListener("keydown", onKey);
    if (VoiceListener.supported() && Speaker.supported()) void latest.current.start();
    return () => {
      closed.current = true;
      window.removeEventListener("keydown", onKey);
      listener.current?.close();
      listener.current = null;
      voice.cancel();
    };
  }, []);

  const tap = async () => {
    if (phase === "off") return start();
    if (phase === "speaking") return interrupt();
    if (phase === "hearing") return listener.current?.finishNow();
    if (phase === "thinking" && idRef.current) {
      await api("POST", `/api/conversations/${encodeURIComponent(idRef.current)}/stop`).catch(() => undefined);
    }
  };

  const supported = VoiceListener.supported() && Speaker.supported();
  const unavailable = !supported
    ? t("cannotRecord")
    : status && !status.available
      ? t("noTranscription")
      : statusError
        ? (statusError as Error).message
        : null;
  const preparing = phase === "speaking" && !sounding;
  const busy = phase === "starting" || phase === "transcribing" || phase === "thinking" || preparing;
  const [label, hint] = STATUS[phase];
  const paused = (phase === "hearing" || phase === "transcribing") && interrupted.current;
  const state = t(preparing ? "labelPreparing" : phase === "hearing" && paused ? "labelPaused" : label);
  const Icon = phase === "off" ? MicOff : busy ? Loader2 : phase === "speaking" ? Volume2 : Mic;

  // A portal: a blurred header or composer would make `fixed` mean "inside it".
  return createPortal(
    <div role="dialog" aria-modal="true" aria-label={t("title")} className="fixed inset-0 z-50 flex flex-col bg-background pt-[env(safe-area-inset-top)]">
      <div className="flex items-center gap-2 border-b px-4 py-2">
        <div className="min-w-0 flex-1">
          <h1 className="text-lg font-semibold">{t("title")}</h1>
          {title ? <p className="truncate text-xs text-muted-foreground">{title}</p> : null}
        </div>
        <Button size="sm" variant="ghost" onClick={() => setShowVoices((s) => !s)} title={t("voices")} aria-label={t("voices")}>
          <Settings2 className="size-4" />
        </Button>
        <Button size="sm" variant="ghost" onClick={close} title={common("close")} aria-label={common("close")}>
          <X className="size-4" />
        </Button>
      </div>

      {showVoices ? (
        <VoiceChoice
          speaker={speaker.current}
          listener={listener.current}
          status={status}
          serverVoice={serverVoice}
          onServerVoice={(v) => {
            Speaker.chooseServerVoice(v);
            setServerVoice(v);
          }}
        />
      ) : null}

      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4">
        <div className="mx-auto max-w-2xl space-y-3">
          {entries.length === 0 && !streamed ? (
            <p className="pt-10 text-center text-sm text-muted-foreground">{t("intro")}</p>
          ) : null}
          {entries.map((e, i) =>
            e.role === "user" ? (
              <div key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl bg-primary px-3 py-2 text-[15px] text-primary-foreground">
                {e.text}
              </div>
            ) : (
              <div key={i} className="max-w-[95%]">
                <Markdown text={e.text} />
              </div>
            ),
          )}
          {streamed ? (
            <div className="max-w-[95%] opacity-70">
              <Markdown text={streamed} />
            </div>
          ) : null}
          {asks.map((a) => (
            <AskCard
              key={a.id}
              id={a.id}
              question={a.question}
              options={a.options}
              answered={a.answered}
              onAnswered={(option) => answered(a, option)}
            />
          ))}
          <div ref={bottom} />
        </div>
      </div>

      <div className="flex flex-col items-center gap-2 border-t px-4 pt-4 pb-[calc(var(--safe-bottom)+1rem)]">
        {error ? <p className="text-center text-xs text-destructive">{error}</p> : null}
        {unavailable ? (
          <p className="text-center text-sm text-muted-foreground">{unavailable}</p>
        ) : (
          <>
            <button
              type="button"
              onClick={() => void tap()}
              className="relative flex size-24 items-center justify-center rounded-full"
              aria-label={hint ? `${state}. ${t(hint)}` : state}
            >
              <span
                className="absolute inset-0 rounded-full bg-primary/20 transition-transform duration-75"
                style={{ transform: `scale(${1 + (phase === "listening" || phase === "hearing" || phase === "speaking" ? level * 0.6 : 0)})` }}
              />
              <span
                className={cn(
                  "relative flex size-20 items-center justify-center rounded-full",
                  phase === "off" ? "bg-muted text-muted-foreground" : "bg-primary text-primary-foreground",
                )}
              >
                <Icon className={cn("size-8", busy && "animate-spin")} />
              </span>
            </button>
            <div className="min-h-16 text-center" aria-live="polite">
              <p className="text-sm font-medium">
                {state}
                {phase === "thinking" && seconds >= SHOW_SECONDS_FROM ? (
                  <span className="font-normal text-muted-foreground tabular-nums" aria-hidden> · {t("seconds", { seconds })}</span>
                ) : null}
              </p>
              {phase === "thinking" && step ? <p className="line-clamp-1 text-xs text-primary">{step}</p> : null}
              {note ? <p className="text-xs text-warning">{note}</p> : hint ? <p className="text-xs text-muted-foreground">{t(hint)}</p> : null}
            </div>
            {phase !== "off" ? (
              <Button size="sm" variant="ghost" onClick={close}>
                {t("end")}
              </Button>
            ) : null}
          </>
        )}
      </div>
    </div>,
    document.body,
  );
}

/** The server voice that reads replies, and, as a fallback, which of the device's
 * own voices reads them in each language. */
function VoiceChoice({
  speaker,
  listener,
  status,
  serverVoice,
  onServerVoice,
}: {
  speaker: Speaker;
  listener: VoiceListener | null;
  status: VoiceStatus | undefined;
  serverVoice: string | null;
  onServerVoice: (voice: string) => void;
}) {
  const t = useT(voicePageMessages);
  const [, refresh] = useState(0);
  const [stats, setStats] = useState<ListenerStats | null>(null);
  useEffect(() => {
    const timer = window.setInterval(() => setStats(listener?.stats() ?? null), 200);
    return () => window.clearInterval(timer);
  }, [listener]);
  const [chosen, setChosen] = useState(Speaker.chosen());
  const [speed, setSpeed] = useState(Speaker.speed);
  useEffect(() => {
    const update = () => refresh((n) => n + 1);
    speechSynthesis.addEventListener("voiceschanged", update);
    return () => speechSynthesis.removeEventListener("voiceschanged", update);
  }, []);
  return (
    <div className="space-y-2 border-b bg-muted/30 px-4 py-3 text-sm">
      <label className="flex items-center gap-2">
        <span className="w-20 text-muted-foreground">{t("speed")}</span>
        <select
          className="min-w-0 flex-1 rounded-md border bg-background px-2 py-1"
          value={speed}
          onChange={(e) => {
            Speaker.chooseSpeed(Number(e.target.value));
            setSpeed(Number(e.target.value));
          }}
        >
          {SPEEDS.map((s) => (
            <option key={s} value={s}>
              {s === 1 ? t("speedNormal") : `${s.toLocaleString(locale())}×`}
            </option>
          ))}
        </select>
      </label>
      {status?.speech ? (
        <div className="flex items-center gap-2">
          <span className="w-20 text-muted-foreground">{t("serverVoice")}</span>
          <select
            className="min-w-0 flex-1 rounded-md border bg-background px-2 py-1"
            value={serverVoice ?? status.voice}
            onChange={(e) => onServerVoice(e.target.value)}
          >
            {status.voices.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
          <Button size="sm" variant="outline" onClick={() => speaker.say(SAMPLES[language()])}>
            {t("test")}
          </Button>
        </div>
      ) : null}
      {status?.speech ? <p className="text-xs text-muted-foreground">{t("browserFallback")}</p> : null}
      {LANGUAGES.map(({ code: lang }) => {
        const voices = Speaker.voices(lang);
        return (
          <div key={lang} className="flex items-center gap-2">
            <span className="w-20 text-muted-foreground">{nativeName(lang)}</span>
            <select
              className="min-w-0 flex-1 rounded-md border bg-background px-2 py-1"
              value={chosen[lang] ?? voices[0]?.voiceURI ?? ""}
              onChange={(e) => {
                Speaker.choose(lang, e.target.value);
                setChosen(Speaker.chosen());
              }}
            >
              {voices.map((v) => (
                <option key={v.voiceURI} value={v.voiceURI}>
                  {v.name} ({v.lang})
                </option>
              ))}
            </select>
            <Button size="sm" variant="outline" onClick={() => speaker.say(SAMPLES[lang], lang)}>
              {t("test")}
            </Button>
          </div>
        );
      })}
      {stats ? (
        <p className="font-mono text-xs text-muted-foreground">
          {t("stats", {
            level: stats.level.toFixed(3),
            background: stats.background.toFixed(3),
            threshold: stats.threshold.toFixed(3),
            mode: stats.mode === "interrupt" ? t("modeInterrupt") : t("modeNormal"),
          })}
          {stats.recording ? t("recording") : ""}
          <br />
          {t("lastVoice", { how: speaker.report })}
        </p>
      ) : null}
      <p className="text-xs text-muted-foreground">
        {t("betterVoices")}
      </p>
    </div>
  );
}
