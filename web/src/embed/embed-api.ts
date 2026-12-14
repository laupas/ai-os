// An embedded chat's API (/embed/<id>/…). It runs in a frame on another site's page,
// where the browser may keep no cookie of ai-os, so it signs in with a token of its
// own, kept for this tab only and sent as a bearer header.

import { ApiError, type Conversation, type ConversationEvent } from "@/lib/api";
import type { LiveSource } from "@/pages/chat/use-live-conversation";

/** The embed's name, from the frame's address `/embed/<id>`. */
export const EMBED = decodeURIComponent(location.pathname.split("/")[2] ?? "");
const BASE = `/embed/${encodeURIComponent(EMBED)}`;
const TOKEN_KEY = `aios-embed-token:${EMBED}`;

let token: string | null = read();
const signedOut = new Set<() => void>();

function read(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function hasToken(): boolean {
  return token !== null;
}

export function setToken(value: string | null) {
  token = value;
  try {
    if (value === null) sessionStorage.removeItem(TOKEN_KEY);
    else sessionStorage.setItem(TOKEN_KEY, value);
  } catch {
    // Kept for as long as the frame stays open.
  }
  if (value === null) signedOut.forEach((listener) => listener());
}

/** Called when the server no longer takes the token (signed out, expired, access gone). */
export function onSignedOut(listener: () => void): () => void {
  signedOut.add(listener);
  return () => signedOut.delete(listener);
}

function headers(extra: Record<string, string> = {}): Record<string, string> {
  return token ? { ...extra, Authorization: `Bearer ${token}` } : extra;
}

export async function embedApi<T = unknown>(method: string, path: string, body?: unknown, extra?: Record<string, string>): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    method,
    headers: headers(body === undefined ? extra : { ...extra, "Content-Type": "application/json" }),
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: "omit",
  });
  if (response.status === 401) setToken(null);
  if (!response.ok) throw new ApiError((await response.text()) || response.statusText, response.status);
  return (await response.json()) as T;
}

/** A file of the embed (an image in a conversation) as an object URL, since an
 * <img> cannot send the token. */
export async function embedBlobUrl(path: string): Promise<string> {
  return URL.createObjectURL(await embedBlob(path));
}

/** A file of the embed as it is, read with the token. */
export async function embedBlob(path: string): Promise<Blob> {
  const response = await fetch(`${BASE}${path}`, { headers: headers(), credentials: "omit" });
  if (response.status === 401) setToken(null);
  if (!response.ok) throw new ApiError((await response.text()) || response.statusText, response.status);
  return response.blob();
}

/** Speech into text, where the embed allows voice and the caller has the right. */
export async function embedTranscribe(audio: Blob): Promise<string> {
  const response = await fetch(`${BASE}/voice/transcriptions`, {
    method: "POST",
    headers: headers({ "Content-Type": audio.type }),
    body: audio,
    credentials: "omit",
  });
  if (response.status === 401) setToken(null);
  if (!response.ok) throw new ApiError((await response.text()) || response.statusText, response.status);
  return ((await response.json()) as { text: string }).text.trim();
}

/** Server-sent events read with fetch, since EventSource cannot send the token.
 * Reconnects after a pause until closed. */
function events(path: string, onOpen: () => void, onEvent: (event: ConversationEvent) => void): () => void {
  const abort = new AbortController();
  const run = async () => {
    while (!abort.signal.aborted) {
      try {
        const response = await fetch(`${BASE}${path}`, { headers: headers(), signal: abort.signal, credentials: "omit" });
        if (response.status === 401) {
          setToken(null);
          return;
        }
        if (!response.ok || !response.body) throw new Error(response.statusText);
        onOpen();
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += value;
          let end: number;
          while ((end = buffer.indexOf("\n\n")) >= 0) {
            const block = buffer.slice(0, end);
            buffer = buffer.slice(end + 2);
            const data = block
              .split("\n")
              .filter((line) => line.startsWith("data: "))
              .map((line) => line.slice(6))
              .join("\n");
            if (data) onEvent(JSON.parse(data) as ConversationEvent);
          }
        }
      } catch {
        if (abort.signal.aborted) return;
      }
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }
  };
  void run();
  return () => abort.abort();
}

export const embedSource: LiveSource = {
  read: (id) => embedApi<Conversation>("GET", `/conversations/${encodeURIComponent(id)}`),
  events: (id, onOpen, onEvent) => events(`/conversations/${encodeURIComponent(id)}/events`, onOpen, onEvent),
};

export interface EmbedInfo {
  title: string;
  greeting: string;
  allowed_origins: string[];
  /** "anonymous": the frame gets a guest session by itself, without a sign-in. */
  access: "signed_in" | "anonymous";
  appearance: EmbedAppearance;
  /** Whether images may be sent. */
  images: boolean;
  /** Whether the chat offers the microphone (to those with the voice right). */
  voice: boolean;
}

/** How the chat looks; the frame uses the colours, header and hint. */
export interface EmbedAppearance {
  mode: "system" | "light" | "dark";
  accent: string;
  show_header: boolean;
  placeholder: string;
  button_label: string;
  button_color: string;
  button_position: "right" | "left";
  panel_width: number;
  panel_height: number;
}

export interface Handoff {
  id: string;
  secret: string;
  code: string;
  expires_at: string;
}
