import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import * as api from "../api";
import type { TestModeEvidenceDetail, TestModeEvidenceItem, TestModeEvidencePage, TestModeEvidenceStatus } from "../types";

const PAGE_SIZE = 25;
const labels: Record<TestModeEvidenceStatus, string> = {
  verified_applied: "Verified applied", verified_no_change: "Verified no change",
  pending: "Pending", unresolved: "Unresolved",
};
interface NoteAttempt { receiptId: string; serializedBody: string; key: string; }

function sourceNotice(source: TestModeEvidenceItem["evidence_source"] | undefined): string {
  if (source === "local_fixture") return "Trusted local fixture — not provider delivery.";
  if (source === "provider_test_mode") {
    return "Configured provider Test Mode source. Classification alone does not prove actual provider delivery.";
  }
  return "Evidence source is fixed by server configuration.";
}

export default function TestModeView() {
  const [page, setPage] = useState<TestModeEvidencePage | null>(null);
  const [offset, setOffset] = useState(0);
  const [listError, setListError] = useState<string | null>(null);
  const [detail, setDetail] = useState<TestModeEvidenceDetail | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [noteText, setNoteText] = useState("");
  const [noteBusy, setNoteBusy] = useState(false);
  const [noteError, setNoteError] = useState<string | null>(null);
  const [noteUnknown, setNoteUnknown] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const listRequest = useRef(0), detailRequest = useRef(0), noteRequest = useRef(0);
  const noteAttempt = useRef<NoteAttempt | null>(null);

  useEffect(() => {
    const requestId = ++listRequest.current;
    const controller = new AbortController();
    setListError(null);
    api.listTestModeEvidence(PAGE_SIZE, offset, controller.signal)
      .then((value) => { if (requestId === listRequest.current) setPage(value); })
      .catch(() => { if (requestId === listRequest.current && !controller.signal.aborted)
        setListError("Evidence could not be loaded."); });
    return () => controller.abort();
  }, [offset, refresh]);

  const openDetail = useCallback((receiptId: string) => {
    const requestId = ++detailRequest.current;
    ++noteRequest.current;
    const controller = new AbortController();
    setSelectedId(receiptId); setDetail(null); setDetailError(null);
    setNoteBusy(false); setNoteError(null); setNoteUnknown(false); noteAttempt.current = null;
    api.getTestModeEvidence(receiptId, controller.signal)
      .then((value) => { if (requestId === detailRequest.current) setDetail(value); })
      .catch(() => { if (requestId === detailRequest.current && !controller.signal.aborted)
        setDetailError("Evidence detail could not be loaded."); });
  }, []);

  const performNote = async (attempt: NoteAttempt) => {
    if (noteBusy) return;
    const requestId = ++noteRequest.current;
    setNoteBusy(true); setNoteError(null); setNoteUnknown(false);
    try {
      await api.appendTestModeNote(attempt.receiptId, attempt.serializedBody, attempt.key);
      if (requestId === noteRequest.current) {
        noteAttempt.current = null; setNoteText(""); openDetail(attempt.receiptId);
      }
    } catch {
      if (requestId === noteRequest.current) {
        setNoteUnknown(true); setNoteError("Note result is unknown. Retry the exact note safely.");
      }
    } finally {
      if (requestId === noteRequest.current) setNoteBusy(false);
    }
  };

  const submitNote = (event: FormEvent) => {
    event.preventDefault();
    if (!selectedId || !noteText.trim() || noteBusy) return;
    const attempt = {
      receiptId: selectedId,
      serializedBody: JSON.stringify({ note_text: noteText }),
      key: crypto.randomUUID(),
    };
    noteAttempt.current = attempt;
    void performNote(attempt);
  };

  return <main className="test-mode-workspace">
    <section className="test-mode-heading">
      <p className="eyebrow">Bounded evidence workspace</p>
      <h1>Test Mode evidence</h1>
      <p>{sourceNotice(detail?.evidence_source ?? page?.items[0]?.evidence_source)} Server-owned scope: test environment, configured account and evidence source.</p>
    </section>
    {listError ? <p role="alert" className="inline-error">{listError}</p> : !page ?
      <div className="workspace-state">Loading evidence…</div> : page.items.length === 0 ?
      <div className="workspace-state">No evidence is present in this trusted scope.</div> :
      <div className="test-mode-grid">
        <section className="evidence-list" aria-label="Test Mode evidence list">
          {page.items.map((item) => <button key={item.receipt_id} type="button"
            className={selectedId === item.receipt_id ? "evidence-row selected" : "evidence-row"}
            onClick={() => openDetail(item.receipt_id)}>
            <span>{item.provider_reference}</span><strong className={`state-badge ${item.evidence_status}`}>
              {labels[item.evidence_status]}</strong><small>{item.event_type}</small>
          </button>)}
          <nav className="pagination" aria-label="Evidence pages">
            <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Previous</button>
            <span>{offset + 1}–{Math.min(offset + PAGE_SIZE, page.total)} of {page.total}</span>
            <button disabled={offset + PAGE_SIZE >= page.total} onClick={() => setOffset(offset + PAGE_SIZE)}>Next</button>
          </nav>
        </section>
        <section className="evidence-detail" aria-live="polite">
          {detailError ? <p role="alert" className="inline-error">{detailError}</p> : !selectedId ?
            <p>Select an evidence receipt.</p> : !detail ? <p>Loading evidence detail…</p> : <>
              <h2>Evidence detail: {detail.provider_reference}</h2>
              <p>{sourceNotice(detail.evidence_source)}</p>
              <dl><div><dt>Status</dt><dd>{labels[detail.evidence_status]}</dd></div>
                <div><dt>Event digest</dt><dd>{detail.event_id_digest}</dd></div>
                <div><dt>Duplicate disposition</dt><dd>{detail.duplicate_disposition}</dd></div>
                <div><dt>Provider state</dt><dd>{detail.provider_state ?? "Not verified"}</dd></div></dl>
              <section className="human-notes" aria-labelledby="notes-heading">
                <h3 id="notes-heading">Human notes</h3>
                {detail.human_notes.length ? detail.human_notes.map((note) =>
                  <article key={note.note_id}><p>{note.note_text}</p><small>Audit {note.audit_event_id}</small></article>) :
                  <p>No human notes appended.</p>}
                <form onSubmit={submitNote}><label htmlFor="test-note">Append human note</label>
                  <textarea id="test-note" maxLength={4000} value={noteText}
                    onChange={(event) => setNoteText(event.target.value)} />
                  <button type="submit" disabled={noteBusy || !noteText.trim()}>Append note</button>
                  {noteError && <p role="alert" className="inline-error">{noteError}</p>}
                  {noteUnknown && noteAttempt.current && <button type="button" onClick={() =>
                    noteAttempt.current && void performNote(noteAttempt.current)}>Retry exact note</button>}
                </form>
              </section>
            </>}
        </section>
      </div>}
    {page && <button className="quiet-button" type="button" onClick={() => setRefresh((value) => value + 1)}>Refresh evidence</button>}
  </main>;
}
