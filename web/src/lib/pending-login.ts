/**
 * A sign-in that is half done, kept in the tab's session storage. A phone often
 * reloads the page when one switches to the chat app to copy a code; with this the
 * page comes back at the same step instead of at the start. Only the ticket (which
 * the server lets live minutes) and what was on screen are kept, never a password.
 */
export type PendingStep = {
  /** The login the ticket belongs to (`sso`, `password`), or none where it is the only one. */
  mode?: string;
  ticket: string;
  method?: string;
  sent?: boolean;
};

export type PendingCode = {
  mode?: string;
  username: string;
  sent: string;
};

const STEP = "aios-login-step";
const CODE = "aios-login-code";

function read<T>(key: string): T | null {
  try {
    const raw = window.sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function write(key: string, value: unknown): void {
  try {
    if (value === null) window.sessionStorage.removeItem(key);
    else window.sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage blocked (private mode): the step just is not resumed after a reload.
  }
}

export const pendingStep = () => read<PendingStep>(STEP);
export const keepStep = (step: PendingStep | null) => write(STEP, step);
export const pendingCode = () => read<PendingCode>(CODE);
export const keepCode = (code: PendingCode | null) => write(CODE, code);

/** Signed in, or started again: nothing is pending any more. */
export function forgetPendingLogin(): void {
  write(STEP, null);
  write(CODE, null);
}
