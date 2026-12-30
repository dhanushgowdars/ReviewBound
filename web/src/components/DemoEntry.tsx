import { demoAction, type DemoState } from "./demoAction";

/** The demo's main action on a page that has no open review. The start page draws its own. */
export default function DemoEntry({ onStart, onRetry, ...state }: DemoState & { onStart: () => void; onRetry: () => void }) {
  const action = demoAction(state);
  return (
    <div className="demo-entry" aria-busy={action.kind === "busy" || undefined}>
      {action.note && <p role={action.kind === "busy" ? "status" : undefined} className="demo-status">{action.note}</p>}
      <button type="button" className="primary demo-start" onClick={action.kind === "retry" ? onRetry : onStart} disabled={action.disabled}>{action.label}</button>
      {action.alert && <p role="alert" className="inline-error">{action.alert}</p>}
    </div>
  );
}
