import { ApiError } from "@/lib/api";

/** What `GET /api/voice` reports: whether dictation and a server voice are set up,
 * the voices the server offers, and the default voice an administrator chose. */
export interface VoiceStatus {
  available: boolean;
  speech: boolean;
  voices: string[];
  voice: string;
}

/** Text into spoken audio (MP3) with the server's voice (the `voice` right).
 * `signal` lets the caller abort the request when the reply is cut off. */
export async function synthesize(text: string, voice: string, signal?: AbortSignal): Promise<Blob> {
  const response = await fetch("/api/voice/speech", {
    method: "POST",
    headers: { "X-Aios": "1", "Content-Type": "application/json" },
    body: JSON.stringify({ text, voice }),
    signal,
  });
  if (!response.ok) throw new ApiError((await response.text()) || response.statusText, response.status);
  return await response.blob();
}
