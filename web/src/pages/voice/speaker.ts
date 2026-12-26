// Reads replies aloud. With a server voice set up (Settings → Speech output) it
// plays natural neural speech from the server, sentence by sentence as the reply is
// written; without one it falls back to the device's own voices (speechSynthesis).
//
// Either way text comes in a sentence at a time while a reply is still being
// written, and a reply keeps the language of its first sentence so the voice does
// not switch halfway. The server voice detects the language itself; the browser
// voices need telling, and English is told apart from the console's language.

import { language } from "@/i18n/i18n";
import type { Language } from "@/i18n/languages";
import { synthesize } from "@/lib/synthesize";
import { stretch } from "@/pages/voice/time-stretch";

export type { Language };

/** Small, frequent words of each language; English is told apart from the console's. */
const WORDS: Record<Language, RegExp> = {
  en: /\b(the|and|is|you|it|of|for|with|have|your|yes|today|tomorrow|can|will|this|that|are|what)\b/gi,
  de: /(?<![\p{L}])(der|die|das|und|ich|nicht|ist|ein|eine|du|sie|mit|für|auf|wir|habe|hast|dein|ja|nein|heute|morgen|gerne|kann)(?![\p{L}])|[äöüß]/giu,
  fr: /(?<![\p{L}])(le|la|les|et|je|tu|vous|est|un|une|des|pas|avec|pour|sur|nous|oui|non|aujourd'hui|demain|ce|que|qui)(?![\p{L}])|[éèêàçù]/giu,
  it: /(?<![\p{L}])(il|lo|la|gli|le|e|io|tu|non|è|un|una|con|per|su|noi|sì|oggi|domani|che|di|del|della)(?![\p{L}])|[àèìòù]/giu,
  pl: /(?<![\p{L}])(i|w|nie|jest|się|to|na|z|że|do|ja|ty|tak|dzisiaj|jutro|mam|masz|jak|co)(?![\p{L}])|[ąćęłńóśźż]/giu,
};
const STORAGE_KEY = "aios.voice.voices";
const SERVER_VOICE_KEY = "aios.voice.server";
const SPEED_KEY = "aios.voice.speed";
/** How fast replies may be read; 1 is the voice's own pace. */
export const SPEEDS = [0.75, 0.9, 1, 1.15, 1.3, 1.5, 1.75, 2];
/** The usual region for a language, when the device has no voice to say which. */
const FALLBACK_TAG: Record<Language, string> = { en: "en-US", de: "de-DE", fr: "fr-FR", it: "it-IT", pl: "pl-PL" };
/** English words a reply needs before it is read in English instead. */
const CLEARLY = 3;
/** A moment of silence as a WAV file. A blob, since the console's policy allows no data: audio. */
function silence(): Blob {
  const samples = 800; // 0.1 s at 8 kHz, 8 bit
  const view = new DataView(new ArrayBuffer(44 + samples));
  const text = (at: number, word: string) => [...word].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF");
  view.setUint32(4, 36 + samples, true);
  text(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, 8000, true);
  view.setUint32(28, 8000, true);
  view.setUint16(32, 1, true);
  view.setUint16(34, 8, true);
  text(36, "data");
  view.setUint32(40, samples, true);
  for (let i = 0; i < samples; i++) view.setUint8(44 + i, 128);
  return new Blob([view], { type: "audio/wav" });
}

/** A player that may play later without a tap: iOS allows that only to an element
 * that has played from one. Call it in the tap, before any await. */
export function unlockedPlayer(): HTMLAudioElement {
  const url = URL.createObjectURL(silence());
  const player = new Audio(url);
  void player
    .play()
    .catch(() => undefined)
    .finally(() => URL.revokeObjectURL(url));
  return player;
}

/** One clip being played. */
interface Clip {
  pause(): void;
  resume(): void;
  /** Ends it without telling anyone. */
  stop(): void;
}

const count = (text: string, words: RegExp) => text.match(words)?.length ?? 0;

/** The language to read `text` in: the console's, unless the text is clearly English. */
export function languageOf(text: string): Language {
  const own = language();
  if (own === "en") return own;
  const english = count(text, WORDS.en);
  return english >= CLEARLY && english > 2 * count(text, WORDS[own]) ? "en" : own;
}

/** Markdown read aloud: keep the words, drop the markup. */
export function forSpeech(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/https?:\/\/\S+/g, "")
    .replace(/[*_`#>|~]/g, "")
    .replace(/^\s*[-+]\s+/gm, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** Prefers the voices Apple, Microsoft and Google ship as their better ones. */
function score(voice: SpeechSynthesisVoice): number {
  const name = voice.name.toLowerCase();
  let points = 0;
  if (name.includes("premium")) points += 4;
  if (name.includes("enhanced") || name.includes("natural") || name.includes("neural")) points += 3;
  if (name.includes("online") || name.includes("google")) points += 1;
  if (voice.localService) points += 1;
  return points;
}

/** The clip at another speed, at its own pitch: a source's playbackRate would raise it. */
function atSpeed(sound: AudioBuffer, context: AudioContext, speed: number): AudioBuffer {
  if (speed === 1) return sound;
  const samples = stretch(sound.getChannelData(0), sound.sampleRate, speed); // the services send mono
  const changed = context.createBuffer(1, samples.length, sound.sampleRate);
  changed.copyToChannel(samples, 0);
  return changed;
}

const IDLE_CHECK_MS = 250;
/** A context whose clock stands still this long after a clip began plays nothing. */
const STUCK_MS = 1200;

export class Speaker {
  // Browser (speechSynthesis) backend.
  private pending = 0;
  private language: Language | null = null;
  private idleCheck: number | undefined;
  // Chrome may never end an utterance it no longer holds a reference to.
  private readonly queued = new Set<SpeechSynthesisUtterance>();

  // Server backend: the chosen voice (null falls back to the browser), a chain that
  // keeps playback in reply order, the audio now playing, in-flight fetches to abort,
  // how many clips are still to play, and a token bumped on cancel to drop stale work.
  private serverVoice: string | null = null;
  private chain: Promise<void> = Promise.resolve();
  private clip: Clip | null = null;
  private player: HTMLAudioElement | null = null;
  private context: AudioContext | null = null;
  private paused = false;
  // The server's voice did not work in this reply: the rest is read by the browser.
  private failed = false;
  private lastPlayed = "-";
  private readonly fetching = new Set<AbortController>();
  private active = 0;
  private epoch = 0;

  private onIdle: (() => void) | null = null;

  /** Told why the server's voice could not be heard; the browser's reads on. */
  onProblem: ((error: string) => void) | null = null;
  /** Told when something is about to be heard, after the wait for it. */
  onSound: (() => void) | null = null;

  /** How the last clip was played, for the numbers under the voices. */
  get report(): string {
    return `${this.lastPlayed} · ${this.context?.state ?? "no context"}`;
  }

  static supported(): boolean {
    return typeof window !== "undefined" && "speechSynthesis" in window;
  }

  static voices(language: Language): SpeechSynthesisVoice[] {
    return speechSynthesis
      .getVoices()
      .filter((v) => v.lang.toLowerCase().startsWith(language))
      .sort((a, b) => score(b) - score(a));
  }

  static chosen(): Partial<Record<Language, string>> {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}");
    } catch {
      return {};
    }
  }

  static choose(language: Language, voiceURI: string): void {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...Speaker.chosen(), [language]: voiceURI }));
    } catch {
      // private mode: the choice lasts for this page only
    }
  }

  /** The server voice this browser remembers, or the given default. */
  static serverVoiceChoice(fallback: string): string {
    try {
      return localStorage.getItem(SERVER_VOICE_KEY) || fallback;
    } catch {
      return fallback;
    }
  }

  static chooseServerVoice(voice: string): void {
    try {
      localStorage.setItem(SERVER_VOICE_KEY, voice);
    } catch {
      // private mode: the choice lasts for this page only
    }
  }

  /** How fast this browser reads replies. Read for every clip, so a change is heard
   * from the next sentence on. */
  static speed(): number {
    try {
      const speed = Number(localStorage.getItem(SPEED_KEY));
      return SPEEDS.includes(speed) ? speed : 1;
    } catch {
      return 1;
    }
  }

  static chooseSpeed(speed: number): void {
    try {
      localStorage.setItem(SPEED_KEY, String(speed));
    } catch {
      // private mode: replies keep the voice's own pace
    }
  }

  /** Picks the backend: a server voice name uses the server; null the browser. */
  useServerVoice(voice: string | null): void {
    this.serverVoice = voice;
  }

  get usingServer(): boolean {
    return this.serverVoice !== null;
  }

  /** Plays through this context, which is running already since it carries the
   * microphone, so iOS needs no tap for it. */
  playThrough(context: AudioContext | null): void {
    this.context = context;
  }

  /** iOS speaks only after a first utterance or clip started from a tap. */
  unlock(): void {
    speechSynthesis.speak(new SpeechSynthesisUtterance(""));
    this.player ??= unlockedPlayer();
  }

  beginReply(): void {
    this.language = null;
    this.failed = false;
  }

  /** Holds the voice where it is, to go on with `resume` or be dropped by `cancel`. */
  pause(): void {
    if (this.paused) return;
    this.paused = true;
    this.clip?.pause();
    if (this.pending > 0) speechSynthesis.pause();
  }

  resume(): void {
    if (!this.paused) return;
    this.paused = false;
    this.clip?.resume();
    speechSynthesis.resume();
  }

  get speaking(): boolean {
    return this.pending > 0 || this.active > 0;
  }

  /** Called once when everything queued has been spoken. The browser engine is also
   * polled, since browsers lose their utterances' end events. */
  whenIdle(callback: () => void): void {
    this.onIdle = callback;
    if (!this.speaking) return this.idle();
    window.clearInterval(this.idleCheck);
    this.idleCheck = window.setInterval(() => {
      const browserDone = this.pending === 0 || (!speechSynthesis.speaking && !speechSynthesis.pending);
      if (!this.paused && browserDone && this.active === 0) this.idle();
    }, IDLE_CHECK_MS);
  }

  say(text: string, language?: Language): void {
    const words = forSpeech(text);
    if (!words) return;
    if (this.serverVoice !== null) return this.sayOnServer(words, this.serverVoice);
    this.sayInBrowser(words, language);
  }

  /** Starts fetching the clip now (so the network overlaps the clip before it) and
   * queues it to play in turn. */
  private sayOnServer(words: string, voice: string): void {
    const myEpoch = this.epoch;
    const controller = new AbortController();
    this.fetching.add(controller);
    const clip = synthesize(words, voice, controller.signal)
      .catch((error: Error) => error)
      .finally(() => this.fetching.delete(controller));
    this.active += 1;
    this.chain = this.chain.then(async () => {
      try {
        if (this.epoch !== myEpoch) return;
        const audio = await clip;
        if (this.epoch !== myEpoch) return;
        if (!(audio instanceof Error) && !this.failed) this.onSound?.();
        const problem = this.failed ? null : audio instanceof Error ? audio : await this.play(audio, myEpoch);
        if (this.epoch !== myEpoch) return;
        if (problem) {
          this.failed = true;
          this.onProblem?.(problem.message);
        }
        if (this.failed) this.sayInBrowser(words);
      } finally {
        this.active = Math.max(0, this.active - 1);
        if (!this.speaking) this.idle();
      }
    });
  }

  /** Plays one clip to its end; what went wrong, if it could not be heard. */
  private async play(blob: Blob, myEpoch: number): Promise<Error | null> {
    try {
      const problem = this.context ? await this.playThroughContext(blob, this.context, myEpoch) : null;
      if (this.epoch !== myEpoch || (this.context && !problem)) return null;
      this.lastPlayed = problem ? `element (${problem.message})` : "element";
      return await this.playInElement(blob);
    } catch (error) {
      return error as Error;
    } finally {
      if (this.epoch === myEpoch) this.clip = null;
    }
  }

  private async playThroughContext(blob: Blob, context: AudioContext, myEpoch: number): Promise<Error | null> {
    try {
      const sound = atSpeed(await context.decodeAudioData(await blob.arrayBuffer()), context, Speaker.speed());
      if (this.epoch !== myEpoch) return null;
      this.lastPlayed = "context";
      return await this.playInContext(sound, context);
    } catch (error) {
      return error as Error;
    }
  }

  private playInContext(sound: AudioBuffer, context: AudioContext): Promise<Error | null> {
    return new Promise((resolve) => {
      let source: AudioBufferSourceNode | null = null;
      let offset = 0;
      let since = 0;
      const halt = () => {
        const old = source;
        source = null;
        old?.stop();
      };
      const clip: Clip = {
        resume: () => {
          const next = context.createBufferSource();
          next.buffer = sound;
          next.connect(context.destination);
          // Stopping a source ends it too: only the current one ends the clip.
          next.onended = () => {
            if (source === next) resolve(null);
          };
          source = next;
          since = context.currentTime;
          next.start(0, offset);
          const began = since;
          window.setTimeout(() => {
            if (source !== next || context.currentTime > began) return;
            halt();
            resolve(new Error(`audio ${context.state}`));
          }, STUCK_MS);
        },
        pause: () => {
          if (!source) return;
          offset = Math.min(sound.duration, offset + context.currentTime - since);
          halt();
        },
        stop: () => {
          halt();
          resolve(null);
        },
      };
      this.clip = clip;
      if (context.state !== "running") void context.resume().catch(() => undefined);
      if (!this.paused) clip.resume();
    });
  }

  private playInElement(blob: Blob): Promise<Error | null> {
    return new Promise((resolve) => {
      const url = URL.createObjectURL(blob);
      const player = (this.player ??= new Audio());
      const done = (problem: Error | null) => {
        player.onended = player.onerror = null;
        URL.revokeObjectURL(url);
        resolve(problem);
      };
      const go = () =>
        void player.play().catch((error: Error) => {
          if (error.name !== "AbortError") done(error); // a pause aborts a play that had not begun
        });
      player.onended = () => done(null);
      player.onerror = () => done(new Error(player.error?.message || "the audio could not be played"));
      player.src = url;
      player.playbackRate = Speaker.speed(); // keeps the pitch by itself
      this.clip = {
        pause: () => player.pause(),
        resume: go,
        stop: () => {
          player.pause();
          done(null);
        },
      };
      if (!this.paused) go();
    });
  }

  private sayInBrowser(words: string, language?: Language): void {
    const lang = language ?? (this.language ??= languageOf(words));
    const utterance = new SpeechSynthesisUtterance(words);
    const voices = Speaker.voices(lang);
    utterance.voice = voices.find((v) => v.voiceURI === Speaker.chosen()[lang]) ?? voices[0] ?? null;
    utterance.lang = utterance.voice?.lang ?? FALLBACK_TAG[lang];
    utterance.rate = Speaker.speed();
    utterance.onend = utterance.onerror = () => {
      this.queued.delete(utterance);
      this.pending = Math.max(0, this.pending - 1);
      if (!this.speaking) this.idle();
    };
    this.queued.add(utterance);
    this.pending += 1;
    this.onSound?.();
    speechSynthesis.speak(utterance);
  }

  cancel(): void {
    this.epoch += 1;
    this.paused = false;
    // Server backend.
    this.fetching.forEach((c) => c.abort());
    this.fetching.clear();
    this.clip?.stop();
    this.clip = null;
    this.active = 0;
    this.chain = Promise.resolve();
    // Browser backend.
    this.pending = 0;
    this.queued.clear();
    speechSynthesis.cancel();
    speechSynthesis.resume(); // a paused engine would stay silent
    this.onIdle = null;
    window.clearInterval(this.idleCheck);
  }

  private idle(): void {
    window.clearInterval(this.idleCheck);
    const callback = this.onIdle;
    this.onIdle = null;
    callback?.();
  }
}
