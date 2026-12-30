// Browser storage for the synthetic demo. Storage can be switched off, so every call is guarded.

const VIEW_KEY = "reviewbound.view";
const CASE_KEY = "reviewbound.demoCase";
const START_KEY = "reviewbound.demoStartKey";
export const DRAFT_PREFIX = "reviewbound.demoDraft.";
export const HISTORICAL_DRAFT_PREFIX = "reviewbound.draft.";

function read(storage: () => Storage, key: string): string | null {
  try { return storage().getItem(key); } catch { return null; }
}

function write(storage: () => Storage, key: string, value: string | null): void {
  try {
    if (value === null) storage().removeItem(key);
    else storage().setItem(key, value);
  } catch {
    // Without storage the page still works; a refresh then starts from the entry screen.
  }
}

const session = () => sessionStorage;
const local = () => localStorage;

/** This tab was in the demo, so a refresh should return to it. */
export const readView = () => read(session, VIEW_KEY);
export const rememberDemoView = () => write(session, VIEW_KEY, "demo");
export const forgetDemoView = () => { write(session, VIEW_KEY, null); write(session, CASE_KEY, null); };
export const readDemoCase = () => read(session, CASE_KEY);
export const rememberDemoCase = (caseId: string) => write(session, CASE_KEY, caseId);

/**
 * The start key: 32 random bytes as base64url, shared by every tab through localStorage, so
 * repeated clicks and tabs reach one session. It can open the session for ten minutes, so it is
 * never put in a URL or log, and it is deleted once a start succeeds.
 */
export const readStartKey = () => {
  const key = read(local, START_KEY);
  return key && /^[A-Za-z0-9_-]{32,128}$/.test(key) ? key : null;
};

export function newStartKey(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  let binary = "";
  bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
  const key = btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  write(local, START_KEY, key);
  return key;
}

export const clearStartKey = () => write(local, START_KEY, null);
