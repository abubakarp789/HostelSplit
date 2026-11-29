import { useState } from "react";
import { copyTextToClipboard } from "../utils/clipboard";

export default function SaveLinkCard({
  householdName,
  inviteUrl,
  onCopy,
  onOpenDashboard,
  onDismiss,
}) {
  const [copied, setCopied] = useState("idle");

  async function handleCopy() {
    const result = await copyTextToClipboard(inviteUrl);
    setCopied(result);
    if (result === "copied" && typeof onCopy === "function") {
      onCopy();
    }
  }

  return (
    <section
      className="card card-success"
      aria-labelledby="save-link-heading"
      aria-live="polite"
    >
      <div className="row" style={{ marginBottom: "0.35rem" }}>
        <h2 id="save-link-heading" className="grow" style={{ marginBottom: 0 }}>
          Save your link
        </h2>
        <button type="button" onClick={onDismiss}>
          Dismiss
        </button>
      </div>
      <p style={{ marginTop: 0 }}>
        Anyone with this private link can view and edit <strong>{householdName}</strong>. Save it
        outside this browser — there is no recovery if lost.
      </p>
      <code className="wrap-code">{inviteUrl}</code>
      <div className="row" style={{ marginTop: "0.75rem" }}>
        <button type="button" className="btn-primary" onClick={handleCopy}>
          {copied === "copied" ? "Copied link" : "Copy link"}
        </button>
        {onOpenDashboard && (
          <button type="button" onClick={onOpenDashboard}>
            Open dashboard
          </button>
        )}
      </div>
      {copied === "copied" && (
        <p role="status" className="success-text" style={{ marginBottom: 0, marginTop: "0.5rem", fontSize: "0.88rem" }}>
          Link copied to clipboard.
        </p>
      )}
      {copied === "manual" && (
        <p className="muted" style={{ marginBottom: 0, marginTop: "0.45rem", fontSize: "0.84rem" }}>
          Clipboard unavailable — select and copy the link above manually.
        </p>
      )}
    </section>
  );
}
