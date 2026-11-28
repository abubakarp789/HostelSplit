import { useMemo, useRef, useState } from "react";
import useDialogA11y from "../utils/useDialogA11y";
import {
  paisaToInputString,
  parseAmountToPaisa,
  repaymentWarning,
  todayPktDate,
} from "../utils/money";

export default function RepaymentDialog({
  members,
  balances,
  initialSuggestion,
  busy,
  onConfirm,
  onCancel,
}) {
  const panelRef = useRef(null);
  useDialogA11y(panelRef, onCancel, busy);
  const defaultSender = useMemo(() => {
    if (initialSuggestion?.sender_id) return initialSuggestion.sender_id;
    const debtor = members.find((m) => (balances?.[m.id] ?? 0) < 0);
    return debtor?.id || members[0]?.id || "";
  }, [initialSuggestion, members, balances]);

  const defaultRecipient = useMemo(() => {
    if (initialSuggestion?.recipient_id) return initialSuggestion.recipient_id;
    const creditor = members.find((m) => m.id !== defaultSender && (balances?.[m.id] ?? 0) > 0);
    if (creditor) return creditor.id;
    const fallback = members.find((m) => m.id !== defaultSender);
    return fallback?.id || "";
  }, [initialSuggestion, members, balances, defaultSender]);

  const [senderId, setSenderId] = useState(defaultSender);
  const [recipientId, setRecipientId] = useState(defaultRecipient);
  const [amountText, setAmountText] = useState(
    initialSuggestion?.amount_paisa ? paisaToInputString(initialSuggestion.amount_paisa) : ""
  );
  const [paymentDate, setPaymentDate] = useState(todayPktDate());
  const [formError, setFormError] = useState("");

  const liveWarnings = useMemo(() => {
    if (!amountText.trim()) return [];
    try {
      const parsed = parseAmountToPaisa(amountText);
      return repaymentWarning(senderId, recipientId, parsed, balances);
    } catch {
      return [];
    }
  }, [senderId, recipientId, amountText, balances]);

  const samePerson = Boolean(senderId && recipientId && senderId === recipientId);
  const maxDate = todayPktDate();

  async function handleSubmit(event) {
    event.preventDefault();
    if (busy) return;
    setFormError("");

    if (!senderId || !recipientId) {
      setFormError("Choose both sender and recipient.");
      return;
    }
    if (senderId === recipientId) {
      setFormError("Sender and recipient must be different members.");
      return;
    }

    let amountPaisa;
    try {
      amountPaisa = parseAmountToPaisa(amountText);
    } catch (err) {
      setFormError(err.message);
      return;
    }

    try {
      await onConfirm({
        sender_id: senderId,
        recipient_id: recipientId,
        amount_paisa: amountPaisa,
        payment_date: paymentDate,
      });
    } catch (err) {
      setFormError(err.message || "Could not record repayment.");
    }
  }

  return (
    <div
      className="dialog-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="repayment-dialog-title"
    >
      <div className="dialog-panel page" ref={panelRef} tabIndex={-1}>
        <div className="row" style={{ marginBottom: "0.75rem" }}>
          <h1 id="repayment-dialog-title" className="grow" style={{ marginBottom: 0 }}>
            Record repayment
          </h1>
          <button type="button" disabled={busy} onClick={onCancel}>
            Cancel
          </button>
        </div>

        <section className="card card-warn" aria-label="Repayment notice">
          <strong>Recorded only — no money moves</strong>
          <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.88rem" }}>
            HostelSplit does not transfer funds or connect to accounts. Only record payments you
            already settled outside the app.
          </p>
        </section>

        <form onSubmit={handleSubmit} className="card">
          <div className="field-group">
            <label htmlFor="rep-sender">From (who paid)</label>
            <select
              id="rep-sender"
              value={senderId}
              onChange={(e) => setSenderId(e.target.value)}
            >
              {members.map((member) => (
                <option key={member.id} value={member.id}>
                  {member.display_name}
                  {member.archived_at ? " (Archived)" : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="field-group">
            <label htmlFor="rep-recipient">To (who received)</label>
            <select
              id="rep-recipient"
              value={recipientId}
              onChange={(e) => setRecipientId(e.target.value)}
            >
              {members.map((member) => (
                <option key={member.id} value={member.id}>
                  {member.display_name}
                  {member.archived_at ? " (Archived)" : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="field-group">
            <label htmlFor="rep-amount">Amount (PKR)</label>
            <input
              id="rep-amount"
              type="text"
              inputMode="decimal"
              value={amountText}
              onChange={(e) => setAmountText(e.target.value)}
              placeholder="e.g. 500"
            />
          </div>

          <div className="field-group">
            <label htmlFor="rep-date">Date</label>
            <input
              id="rep-date"
              type="date"
              min="2020-01-01"
              max={maxDate}
              value={paymentDate}
              onChange={(e) => setPaymentDate(e.target.value)}
            />
          </div>

          {samePerson && (
            <p role="alert" className="error-text">
              Sender and recipient must be different members.
            </p>
          )}

          {!samePerson && liveWarnings.length > 0 && (
            <div className="card card-warn" aria-live="polite" style={{ marginBottom: "0.9rem" }}>
              <strong style={{ display: "block", marginBottom: "0.25rem" }}>
                Heads up (you can still record this)
              </strong>
              <ul className="list-plain">
                {liveWarnings.map((warning) => (
                  <li key={warning} style={{ fontSize: "0.88rem", padding: "0.15rem 0" }}>
                    {warning}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {formError && (
            <p role="alert" className="error-text">
              {formError}
            </p>
          )}

          <button type="submit" disabled={busy || samePerson} className="btn-primary btn-full">
            {busy ? "Recording..." : "Confirm recorded repayment"}
          </button>
        </form>
      </div>
    </div>
  );
}
