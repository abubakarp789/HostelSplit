import { useRef, useState } from "react";
import useDialogA11y from "../utils/useDialogA11y";

export default function SummaryDialog({ summaryText, snapshotPkt, isStale, onClose }) {
  const panelRef = useRef(null);
  const textareaRef = useRef(null);
  const [copyStatus, setCopyStatus] = useState("idle");
  useDialogA11y(panelRef, onClose, false);

  async function handleCopy() {
    if (!summaryText) return;
    try {
      if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") {
        throw new Error("Clipboard unavailable");
      }
      await navigator.clipboard.writeText(summaryText);
      setCopyStatus("copied");
    } catch {
      setCopyStatus("manual");
      const el = textareaRef.current;
      if (el) {
        el.focus();
        el.select();
        try {
          el.setSelectionRange(0, summaryText.length);
        } catch {
          // Ignore selection range errors on unsupported browsers
        }
      }
    }
  }

  return (
    <div
      className="dialog-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="summary-dialog-title"
    >
      <div className="dialog-panel page" ref={panelRef} tabIndex={-1}>
        <div className="row" style={{ marginBottom: "0.75rem" }}>
          <div className="grow">
            <h1 id="summary-dialog-title" style={{ marginBottom: "0.15rem" }}>
              WhatsApp summary
            </h1>
            {snapshotPkt && <div className="muted">Snapshot: {snapshotPkt}</div>}
          </div>
          <button type="button" onClick={onClose}>
            Close
          </button>
        </div>

        {isStale && (
          <section className="card card-warn" role="alert">
            <strong>Stale cached preview</strong>
            <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.86rem" }}>
              Could not reach the server to refresh. Reconnect and refresh before recording any
              repayment.
            </p>
          </section>
        )}

        <section className="card">
          <label htmlFor="summary-preview-text">Plain-text summary (no private link included)</label>
          <textarea
            id="summary-preview-text"
            ref={textareaRef}
            readOnly
            rows={15}
            value={summaryText}
            className="summary-textarea"
          />

          <div className="row" style={{ marginTop: "0.75rem" }}>
            <button type="button" className="btn-primary grow" onClick={handleCopy}>
              {copyStatus === "copied" ? "Copied summary" : "Copy summary"}
            </button>
          </div>

          {copyStatus === "copied" && (
            <p role="status" className="success-text" style={{ marginBottom: 0, marginTop: "0.5rem", fontSize: "0.9rem" }}>
              Copied to clipboard. Paste it into your chat draft.
            </p>
          )}
          {copyStatus === "manual" && (
            <p role="alert" className="muted" style={{ marginBottom: 0, marginTop: "0.5rem" }}>
              Clipboard copy is unavailable here — the summary text above is selected so you can copy
              it manually.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
