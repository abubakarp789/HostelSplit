import { useMemo, useRef, useState } from "react";
import useDialogA11y from "../utils/useDialogA11y";
import {
  formatPkr,
  paisaToInputString,
  parseAmountToPaisa,
  splitEqual,
  todayPktDate,
} from "../utils/money";

export default function ExpenseDialog({ members, expense, busy, onSave, onCancel }) {
  const panelRef = useRef(null);
  useDialogA11y(panelRef, onCancel, busy);
  const activeMembers = useMemo(
    () => members.filter((m) => !m.archived_at),
    [members]
  );

  const initialParticipantIds = useMemo(() => {
    if (expense) {
      return expense.shares.map((s) => s.member_id);
    }
    return activeMembers.map((m) => m.id);
  }, [expense, activeMembers]);

  const initialPayerId = useMemo(() => {
    if (expense) return expense.payer_id;
    return activeMembers[0]?.id || "";
  }, [expense, activeMembers]);

  const [title, setTitle] = useState(expense ? expense.title : "");
  const [amountText, setAmountText] = useState(expense ? paisaToInputString(expense.amount_paisa) : "");
  const [expenseDate, setExpenseDate] = useState(expense ? expense.expense_date : todayPktDate());
  const [payerId, setPayerId] = useState(initialPayerId);
  const [selectedIds, setSelectedIds] = useState(initialParticipantIds);
  const [formError, setFormError] = useState("");

  // Retain archived selections if already present on edit; disallow introducing new archived members.
  const selectablePayers = useMemo(() => {
    const allowedArchivedId = expense?.payer_id;
    return members.filter((m) => !m.archived_at || m.id === allowedArchivedId);
  }, [members, expense]);

  const selectableParticipants = useMemo(() => {
    const oldSet = new Set(expense ? expense.shares.map((s) => s.member_id) : []);
    return members.filter((m) => !m.archived_at || oldSet.has(m.id));
  }, [members, expense]);

  const preview = useMemo(() => {
    let parsedPaisa = null;
    try {
      if (amountText.trim()) {
        parsedPaisa = parseAmountToPaisa(amountText);
      }
    } catch {
      parsedPaisa = null;
    }

    if (parsedPaisa === null || selectedIds.length === 0) {
      return null;
    }

    const shares = splitEqual(parsedPaisa, selectedIds, members);
    const includedSet = new Set(selectedIds);
    const excluded = selectableParticipants.filter((m) => !includedSet.has(m.id));
    const hasRemainder = parsedPaisa % selectedIds.length !== 0;

    return { shares, excluded, hasRemainder };
  }, [amountText, selectedIds, members, selectableParticipants]);

  function toggleParticipant(memberId) {
    setSelectedIds((prev) =>
      prev.includes(memberId) ? prev.filter((id) => id !== memberId) : [...prev, memberId]
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (busy) return;
    setFormError("");

    const cleanedTitle = title.trim();
    if (!cleanedTitle) {
      setFormError("Enter an expense title.");
      return;
    }

    let amountPaisa;
    try {
      amountPaisa = parseAmountToPaisa(amountText);
    } catch (err) {
      setFormError(err.message);
      return;
    }

    if (!payerId) {
      setFormError("Select who paid.");
      return;
    }

    if (selectedIds.length === 0) {
      setFormError("Select at least one participant.");
      return;
    }

    try {
      await onSave({
        title: cleanedTitle,
        payer_id: payerId,
        amount_paisa: amountPaisa,
        expense_date: expenseDate,
        participant_ids: selectedIds,
      });
    } catch (err) {
      // Preserve all draft fields on error
      setFormError(err.message || "Could not save expense.");
    }
  }

  const maxDate = todayPktDate();

  return (
    <div className="dialog-backdrop" role="dialog" aria-modal="true" aria-labelledby="expense-dialog-title">
      <div className="dialog-panel page" ref={panelRef} tabIndex={-1}>
        <div className="row" style={{ marginBottom: "0.75rem" }}>
          <h1 id="expense-dialog-title" className="grow" style={{ marginBottom: 0 }}>
            {expense ? "Edit expense" : "Add expense"}
          </h1>
          <button type="button" disabled={busy} onClick={onCancel}>
            Cancel
          </button>
        </div>

        <form onSubmit={handleSubmit} className="card">
          <div className="field-group">
            <label htmlFor="exp-title">Title</label>
            <input
              id="exp-title"
              type="text"
              maxLength={100}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Groceries or Internet"
            />
          </div>

          <div className="field-group">
            <label htmlFor="exp-amount">Amount (PKR)</label>
            <input
              id="exp-amount"
              type="text"
              inputMode="decimal"
              value={amountText}
              onChange={(e) => setAmountText(e.target.value)}
              placeholder="e.g. 3000 or 100.50"
            />
          </div>

          <div className="field-group">
            <label htmlFor="exp-date">Date</label>
            <input
              id="exp-date"
              type="date"
              min="2020-01-01"
              max={maxDate}
              value={expenseDate}
              onChange={(e) => setExpenseDate(e.target.value)}
            />
          </div>

          <div className="field-group">
            <label htmlFor="exp-payer">Paid by</label>
            <select
              id="exp-payer"
              value={payerId}
              onChange={(e) => setPayerId(e.target.value)}
            >
              {selectablePayers.map((member) => (
                <option key={member.id} value={member.id}>
                  {member.display_name}
                  {member.archived_at ? " (Archived — historical)" : ""}
                </option>
              ))}
            </select>
          </div>

          <fieldset className="fieldset-box">
            <legend style={{ fontWeight: 600 }}>Shared by (participants)</legend>
            <p className="muted" style={{ marginTop: 0, fontSize: "0.85rem" }}>
              Check only the roommates who shared this cost.
            </p>
            {selectableParticipants.map((member) => {
              const checked = selectedIds.includes(member.id);
              return (
                <label key={member.id} className="checkbox-row">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleParticipant(member.id)}
                  />
                  <span>
                    {member.display_name}
                    {member.archived_at ? " (Archived — historical)" : ""}
                  </span>
                </label>
              );
            })}
          </fieldset>

          <section className="card" style={{ background: "#f8fafc", marginTop: "0.75rem" }} aria-live="polite">
            <h2 style={{ fontSize: "1rem", marginBottom: "0.4rem" }}>Live share preview</h2>
            {preview ? (
              <>
                <ul className="list-plain">
                  {preview.shares.map((share) => (
                    <li key={share.member_id} className="row" style={{ padding: "0.2rem 0" }}>
                      <span className="grow">{share.display_name}</span>
                      <strong className="amount-end">{formatPkr(share.share_paisa)}</strong>
                    </li>
                  ))}
                </ul>
                <p className="muted" style={{ marginBottom: 0, marginTop: "0.5rem" }}>
                  <strong>Excluded:</strong>{" "}
                  {preview.excluded.length > 0
                    ? preview.excluded.map((m) => m.display_name).join(", ")
                    : "None (everyone active included)"}
                </p>
                {preview.hasRemainder && (
                  <p className="muted" style={{ marginBottom: 0, marginTop: "0.35rem", fontSize: "0.85rem" }}>
                    1-paisa remainder is assigned by join order so shares total exactly.
                  </p>
                )}
              </>
            ) : (
              <p className="muted" style={{ marginBottom: 0 }}>
                Enter a valid PKR amount and select at least one participant to preview shares.
              </p>
            )}
          </section>

          {formError && (
            <p role="alert" className="error-text">
              {formError}
            </p>
          )}

          <button type="submit" disabled={busy} className="btn-primary btn-full">
            {busy ? "Saving..." : expense ? "Save changes" : "Save expense"}
          </button>
        </form>
      </div>
    </div>
  );
}
