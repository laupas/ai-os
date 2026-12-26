import { useQuery } from "@tanstack/react-query";
import { Loader2, Mic, MicOff, Settings2, Volume2, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Button } from "@/components/ui/button";
import { api, type ConversationEvent } from "@/lib/api";
import { transcribe } from "@/lib/transcribe";
import type { VoiceStatus } from "@/lib/synthesize";
import { cn } from "@/lib/utils";
import { Markdown } from "@/pages/chat/markdown";
import { AskCard } from "@/pages/chat/message-views";
import { matchOption } from "@/pages/voice/option-matcher";
import { Speaker } from "@/pages/voice/speaker";
import { language, locale, tr, useT } from "@/i18n/i18n";
import { LANGUAGES, nativeName, type Language } from "@/i18n/languages";
import { commonMessages } from "@/i18n/messages/common";
import { voicePageMessages } from "@/i18n/messages/voice-page";
import { VoiceListener, type ListenerStats } from "@/pages/voice/voice-listener";

type Phase = "off" | "listening" | "hearing" | "transcribing" | "thinking" | "speaking" | "answering";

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
/** "Stopp, what about tomorrow?": the command is what follows. */
const LEADING_STOP = /^\W*(stopp?|halt|arrête|arrete|basta)\b[\s,.!?:;-]*/i;
/** A sentence is complete once whitespace follows its end. */
const SENTENCE_END = /[.!?…:](?=\s)|\n/g;

const LABELS: Record<Phase, "labelOff" | "labelListening" | "labelHearing" | "labelTranscribing" | "labelThinking" | "labelSpeaking" | "labelAnswering"> = {
  off: "labelOff",
  listening: "labelListening",
  hearing: "labelHearing",
  transcribing: "labelTranscribing",
  thinking: "labelThinking",
  speaking: "labelSpeaking",
  answering: "labelAnswering",
};

/** A greeting in each language, for trying a voice out: in the voice's language, not the console's. */
const SAMPLES: Record<Language, string> = {
  en: "Hello, I am ai-os.",
  de: "Hallo, ich bin ai-os.",
  fr: "Bonjour, je suis ai-os.",
  it: "Ciao, sono ai-os.",
  pl: "Cześć, jestem ai-os.",
};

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
 * one with the first thing said. What was said is in the chat once it closes. */
export function VoiceMode({
  conversationId: existing = null,
  agent = null,
  autoStart,
  onClose,
}: {
  conversationId?: string | null;
  /** Who a new conversation is with; null for the orchestrator. */
  agent?: string | null;
  /** Listen at once: only when opened by a tap, which browsers want for audio. */
  autoStart: boolean;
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
  const [entries, setEntries] = useState<Entry[]>([]);
  const [streamed, setStreamed] = useState("");
  const [step, setStep] = useState<string | null>(null);
  const [asks, setAsks] = useState<Ask[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(existing);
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
  // The question the turn is waiting for, if any.
  const pendingAsk = useRef<Ask | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const setPhase = useCallback((next: Phase) => {
    phaseRef.current = next;
    setPhaseState(next);
  }, []);

  const inTurn = () => phaseRef.current === "thinking" || phaseRef.current === "speaking";

  const listen = useCallback(() => {
    setPhase("listening");
    listener.current?.listen();
  }, [setPhase]);

  const speak = useCallback(
    (text: string) => {
      if (!inTurn() || reply.current.muted || !text.trim()) return;
      speaker.current.say(text);
      setPhase("speaking");
      listener.current?.listen("interrupt");
    },
    [setPhase],
  );

  /** Says something now, whatever the reply's state, and then listens in `next`. */
  const sayThen = useCallback(
    (text: string, next: Phase) => {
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
    try {
      const { stopped } = await api<{ stopped: boolean }>("POST", `/api/conversations/${encodeURIComponent(idRef.current)}/stop`);
      if (stopped) stoppedReplies.current += 1;
    } catch {
      // the turn ends on its own; its reply is then just not spoken
    }
  }, []);

  const send = useCallback(
    async (text: string) => {
      turnRunning.current = true;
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
        if (NOISE.test(text)) {
          if (ask) {
            setPhase(ask.voiceAnswerable ? "answering" : "thinking");
            return listener.current?.listen();
          }
          if (!turnRunning.current || reply.current.muted) return listen();
          setPhase("thinking"); // nothing said; the answer is still to come
          return listener.current?.listen();
        }
        if (ask && !STOP.test(text)) return await answerByVoice(ask, text);
        pendingAsk.current = null;
        await stopTurn();
        if (STOP.test(text)) return listen();
        await send(text.replace(LEADING_STOP, "") || text);
      } catch (e) {
        setError((e as Error).message);
        listen();
      }
    },
    [answerByVoice, listen, send, setPhase, stopTurn],
  );

  // The conversation's events: the reply as it is written, steps, approvals, the end.
  useEffect(() => {
    if (!conversationId) return;
    const source = new EventSource(`/api/conversations/${encodeURIComponent(conversationId)}/events`);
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
        if (stoppedReplies.current > 0) {
          stoppedReplies.current -= 1;
          return;
        }
        turnRunning.current = false;
        const text = event.message.text;
        const said = r.segment.slice(0, r.spoken);
        speak(text.startsWith(said) ? text.slice(r.spoken) : r.spoken === 0 ? text : "");
        setEntries((e) => [...e, { role: "assistant", text }]);
        setStreamed("");
        setStep(null);
        if (inTurn()) speaker.current.whenIdle(() => inTurn() && listen());
      }
    };
    return () => source.close();
  }, [conversationId, listen, sayThen, speak, speakFinishedSentences]);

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
    speaker.current.unlock();
    const l = new VoiceListener({
      onLevel: setLevel,
      onSpeech: () => {
        if (phaseRef.current === "speaking") {
          reply.current.muted = true;
          speaker.current.cancel();
        }
        setPhase("hearing");
      },
      onUtterance: (audio) => void heard(audio),
    });
    listener.current = l;
    try {
      await l.open();
      if (listener.current === l) listen();
    } catch (e) {
      l.close();
      if (listener.current !== l) return;
      listener.current = null;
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
  const latest = useRef({ start, close });
  latest.current = { start, close };
  useEffect(() => {
    const voice = speaker.current;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") latest.current.close();
    };
    closed.current = false;
    window.addEventListener("keydown", onKey);
    if (autoStart && VoiceListener.supported() && Speaker.supported()) void latest.current.start();
    return () => {
      closed.current = true;
      window.removeEventListener("keydown", onKey);
      listener.current?.close();
      listener.current = null;
      voice.cancel();
    };
  }, [autoStart]);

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
  const busy = phase === "transcribing" || phase === "thinking";
  const Icon = phase === "off" ? MicOff : busy ? Loader2 : phase === "speaking" ? Volume2 : Mic;

  // A portal: a blurred header or composer would make `fixed` mean "inside it".
  return createPortal(
    <div role="dialog" aria-modal="true" aria-label={t("title")} className="fixed inset-0 z-50 flex flex-col bg-background pt-[env(safe-area-inset-top)]">
      <div className="flex items-center gap-2 border-b px-4 py-2">
        <h1 className="flex-1 text-lg font-semibold">{t("title")}</h1>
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
          {step && phase === "thinking" ? <p className="text-xs text-muted-foreground">{step}</p> : null}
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
              aria-label={t(LABELS[phase])}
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
            <p className="text-sm text-muted-foreground">{phase === "thinking" && step ? step : t(LABELS[phase])}</p>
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
  useEffect(() => {
    const update = () => refresh((n) => n + 1);
    speechSynthesis.addEventListener("voiceschanged", update);
    return () => speechSynthesis.removeEventListener("voiceschanged", update);
  }, []);
  return (
    <div className="space-y-2 border-b bg-muted/30 px-4 py-3 text-sm">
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
        </p>
      ) : null}
      <p className="text-xs text-muted-foreground">
        {t("betterVoices")}
      </p>
    </div>
  );
}
