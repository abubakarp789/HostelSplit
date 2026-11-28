import { useRef } from "react";
import useDialogA11y from "../utils/useDialogA11y";
import { formatBalanceLabel, formatPkr, formatSignedPkr } from "../utils/money";

export default function MemberBreakdownDialog({
  member,
  breakdown,
  dashboardBalance,
  onOpenExpense,
  onClose,
}) {
  const panelRef = useRef(null);
  useDialogA11y(panelRef, onClose, false);

  if (!member || !breakdown) return null;

  const items = breakdown.items || [];
  const netPaisa = breakdown.net_paisa ?? dashboardBalance ?? 0;

  return (
    <div
      className="dialog-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="breakdown-dialog-title"
    >
      <div className="dialog-panel page" ref={panelRef} tabIndex={-1}>
        <div className="row" style={{ marginBottom: "0.75rem" }}>
          <div className="grow">
            <h1 id="breakdown-dialog-title" style={{ marginBottom: "0.15rem" }}>
              Why do I owe this?
            </h1>
            <div className="muted">
              {member.display_name}
              {member.archived_at ? " (Archived)" : ""}
            </div>
          </div>
          <button type="button" onClick={onClose}>
            Close
          </button>
        </div>

        <section className="card">
          <div className="row" style={{ marginBottom: "0.5rem" }}>
            <span className="grow">Current net balance</span>
            <strong>{formatBalanceLabel(netPaisa)}</strong>
          </div>
          <p className="muted" style={{ margin: 0, fontSize: "0.86rem" }}>
            Suggested transfers are household-wide netting across all active entries, not a
            reconstruction of who originally lent to whom.
          </p>
        </section>

        <section className="card" aria-labelledby="equation-heading">
          <h2 id="equation-heading" style={{ fontSize: "1rem", marginBottom: "0.5rem" }}>
            Balance equation
          </h2>
          <ul className="list-plain">
            <li className="row" style={{ padding: "0.25rem 0" }}>
              <span className="grow">Expenses paid</span>
              <strong className="amount-end">+{formatPkr(breakdown.paid_paisa)}</strong>
            </li>
            <li className="row" style={{ padding: "0.25rem 0" }}>
              <span className="grow">Assigned expense shares</span>
              <strong className="amount-end">−{formatPkr(breakdown.share_paisa)}</strong>
            </li>
            <li className="row" style={{ padding: "0.25rem 0" }}>
              <span className="grow">Repayments sent</span>
              <strong className="amount-end">+{formatPkr(breakdown.sent_paisa)}</strong>
            </li>
            <li className="row" style={{ padding: "0.25rem 0" }}>
              <span className="grow">Repayments received</span>
              <strong className="amount-end">−{formatPkr(breakdown.received_paisa)}</strong>
            </li>
            <li
              className="row"
              style={{
                padding: "0.5rem 0 0.1rem",
                marginTop: "0.35rem",
                borderTop: "1px solid var(--border)",
              }}
            >
              <strong className="grow">Resulting net (paid − shares + sent − received)</strong>
              <strong className="amount-end">{formatBalanceLabel(netPaisa)}</strong>
            </li>
          </ul>
        </section>

        <section className="card" aria-labelledby="activity-heading">
          <h2 id="activity-heading" style={{ fontSize: "1rem", marginBottom: "0.5rem" }}>
            Activity ({items.length})
          </h2>
          {items.length === 0 ? (
            <p className="muted" style={{ marginBottom: 0 }}>
              No activity; PKR 0.
            </p>
          ) : (
            <ul className="list-plain">
              {items.map((item) => {
                if (item.kind === "expense") {
                  return (
                    <li key={`exp-${item.id}`} className="member-item">
                      <div className="row">
                        <strong className="grow">{item.title}</strong>
                        <strong>{formatSignedPkr(item.contribution_paisa)}</strong>
                      </div>
                      <div className="muted" style={{ fontSize: "0.85rem", marginTop: "0.2rem" }}>
                        {item.date} · Paid by {item.payer_name} · Total {formatPkr(item.total_paisa)}
                      </div>
                      <div className="muted" style={{ fontSize: "0.85rem" }}>
                        Paid {formatPkr(item.paid_paisa)} − Share {formatPkr(item.share_paisa)}
                      </div>
                      <div className="muted" style={{ fontSize: "0.83rem" }}>
                        Shared by: {item.participant_names.join(", ")}
                      </div>
                      <div style={{ marginTop: "0.45rem" }}>
                        <button
                          type="button"
                          onClick={() => onOpenExpense(item.id)}
                        >
                          View expense detail
                        </button>
                      </div>
                    </li>
                  );
                }

                return (
                  <li key={`rep-${item.id}`} className="member-item">
                    <div className="row">
                      <strong className="grow">
                        Repayment: {item.sender_name} → {item.recipient_name}
                      </strong>
                      <strong>{formatSignedPkr(item.contribution_paisa)}</strong>
                    </div>
                    <div className="muted" style={{ fontSize: "0.85rem", marginTop: "0.2rem" }}>
                      {item.date} · {item.sent_paisa > 0 ? "Sent" : "Received"}{" "}
                      {formatPkr(item.amount_paisa)}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
