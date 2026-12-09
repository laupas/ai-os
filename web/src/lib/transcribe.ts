import { ApiError, api } from "@/lib/api";
import { useQuery } from "@tanstack/react-query";

/** Speech into text with the server's transcription (the `voice` right). */
export async function transcribe(audio: Blob): Promise<string> {
  const response = await fetch("/api/voice/transcriptions", {
    method: "POST",
    headers: { "X-Aios": "1", "Content-Type": audio.type },
    body: audio,
  });
  if (!response.ok) throw new ApiError((await response.text()) || response.statusText, response.status);
  return ((await response.json()) as { text: string }).text.trim();
}

/** Whether the caller may dictate: the right, and transcription set up. */
export function useVoiceAvailable(): boolean {
  const { data } = useQuery({
    queryKey: ["voice"],
    queryFn: () => api<{ available: boolean }>("GET", "/api/voice"),
    retry: false,
    staleTime: 5 * 60_000,
  });
  return !!data?.available;
}
