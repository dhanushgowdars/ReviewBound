import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "../shell/icons";

/** A hash is shown short. Its full value is in the title and goes to the clipboard. */
export const shorten = (text: string) => (/^[0-9a-f]{40,}$/.test(text) ? `${text.slice(0, 10)}…${text.slice(-6)}` : text);

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false), timer = useRef(0);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true); timer.current = window.setTimeout(() => setCopied(false), 1600);
    } catch { /* The browser refused. The full value can still be selected. */ }
  };
  return <button type="button" className="copy" aria-label={copied ? `Copied ${label}` : `Copy ${label}`} title={copied ? "Copied" : "Copy"} onClick={() => void copy()}>
    {copied ? <Check size={14} weight="bold" aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}</button>;
}
