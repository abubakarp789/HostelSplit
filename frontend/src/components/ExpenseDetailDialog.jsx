import { useRef } from "react";
import useDialogA11y from "../utils/useDialogA11y";
import { formatPkr } from "../utils/money";

export default function ExpenseDetailDialog({
  expense,
  memberById,
  busy,
  actionError,
  confirmDelete,
  onEdit,
  onAskDelete,
  onCancelDelete,
  onConfirmDelete,
  onClose,
}) {
  const panelRef = useRef(null);
  useDialogA11y(panelRef, onClose, busy);

  if (!expense) return null;

  return (
    <div className="dialog-backdrop" role="dialog" aria-modal="true" aria-labelledby="detail-title">
      <div className="dialog-panel page" ref={panelRef} tabIndex={-1}>
        <div className="row" style={{ marginBottom: "0.75rem" }}>
          <h1 id="detail-title" className="grow" style={{ marginBottom: 0 }}>
            {expense.title}
          </h1>
          <button type="button" disabled={busy} onClick={onClose}>
            Close
          </button>
        </div>

        <section className="card">
          <p>
            <strong>Amount:</strong> {formatPkr(expense.amount_paisa)}
          </p>
          <p>
            <strong>Date:</strong> {expense.expense_date}
          </p>
          <p>
            <strong>Paid by:</strong> {memberById.get(expense.payer_id)?.display_name || "Unknown"}
          </p>

          <h2 style={{ fontSize: "1rem", marginTop: "1rem" }}>Participant shares</h2>
          <ul className="list-plain">
            {expense.shares.map((s) => (
              <li key={s.member_id} className="row" style={{ padding: "0.25rem 0" }}>
                <span className="grow">{memberById.get(s.member_id)?.display_name || "Unknown"}</span>
                <strong className="amount-end">{formatPkr(s.share_paisa)}</strong>
              </li>
            ))}
          </ul>

          {actionError && (
            <p role="alert" className="error-text">
              {actionError}
            </p>
          )}

          {confirmDelete ? (
            <div className="card card-warn" style={{ marginTop: "1rem", marginBottom: 0 }}>
              <p style={{ marginTop: 0 }}>
                Delete this expense? Balances will update immediately.
              </p>
              <div className="row">
                <button
                  type="button"
                  className="btn-danger"
                  disabled={busy}
                  onClick={onConfirmDelete}
                >
                  {busy ? "Deleting..." : "Confirm delete"}
                </button>
                <button type="button" disabled={busy} onClick={onCancelDelete}>
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <div className="row" style={{ marginTop: "1rem" }}>
              <button
                type="button"
                className="btn-primary"
                disabled={busy}
                onClick={onEdit}
              >
                Edit expense
              </button>
              <button
                type="button"
                className="btn-danger"
                disabled={busy}
                onClick={onAskDelete}
              >
                Delete expense
              </button>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
