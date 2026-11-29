import { useCallback, useEffect, useRef, useState } from "react";
import ExpenseDetailDialog from "../components/ExpenseDetailDialog";
import ExpenseDialog from "../components/ExpenseDialog";
import HouseholdSettingsDialog from "../components/HouseholdSettingsDialog";
import MemberBreakdownDialog from "../components/MemberBreakdownDialog";
import RepaymentDialog from "../components/RepaymentDialog";
import SaveLinkCard from "../components/SaveLinkCard";
import SummaryDialog from "../components/SummaryDialog";
import {
  addExpense,
  addMember,
  deleteExpense,
  deleteHousehold,
  getHousehold,
  recordRepayment,
  updateExpense,
  updateMember,
  voidRepayment,
} from "../services/api";
import {
  clearLinkPromptPending,
  getSavedToken,
  isLinkPromptPending,
  parseInviteLinkInput,
  removeSavedHousehold,
  saveHouseholdLocally,
} from "../services/storage";
import {
  applyDialogMutationError,
  getAddExpenseAvailability,
  isUnavailableError,
} from "../utils/householdUi";
import { formatBalanceLabel, formatPkr } from "../utils/money";

export default function HouseholdScreen({ householdId, onNavigate }) {
  const [token, setToken] = useState(() => getSavedToken(householdId));
  const [snapshot, setSnapshot] = useState(null);
  const [status, setStatus] = useState(() => (getSavedToken(householdId) ? "loading" : "missing_token"));
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [lastRefreshed, setLastRefreshed] = useState("");
  const [activeTab, setActiveTab] = useState("expenses");
  const hasSnapshotRef = useRef(false);

  // Missing-token prompt state
  const [pastedLink, setPastedLink] = useState("");
  const [pasteError, setPasteError] = useState("");

  // Settings & Summary dialog state
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [summaryBusy, setSummaryBusy] = useState(false);
  const [summaryStale, setSummaryStale] = useState(false);
  const [summaryError, setSummaryError] = useState("");
  const [showSaveLinkCard, setShowSaveLinkCard] = useState(() => isLinkPromptPending(householdId));
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  // Add/edit member state
  const [newMemberName, setNewMemberName] = useState("");
  const [memberBusy, setMemberBusy] = useState(false);
  const [memberError, setMemberError] = useState("");
  const [editingMemberId, setEditingMemberId] = useState("");
  const [editingName, setEditingName] = useState("");

  // Expense dialogs state
  const [expenseFormOpen, setExpenseFormOpen] = useState(false);
  const [editingExpense, setEditingExpense] = useState(null);
  const [detailExpenseId, setDetailExpenseId] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState("");
  const [expenseBusy, setExpenseBusy] = useState(false);
  const [expenseActionError, setExpenseActionError] = useState("");

  // Breakdown & Repayment dialogs state
  const [breakdownMemberId, setBreakdownMemberId] = useState("");
  const [repaymentFormOpen, setRepaymentFormOpen] = useState(false);
  const [repaymentSuggestion, setRepaymentSuggestion] = useState(null);
  const [repaymentBusy, setRepaymentBusy] = useState(false);
  const [repaymentWarnings, setRepaymentWarnings] = useState([]);
  const [repaymentActionError, setRepaymentActionError] = useState("");
  const [confirmVoidRepaymentId, setConfirmVoidRepaymentId] = useState("");

  const transitionToUnavailable = useCallback(() => {
    removeSavedHousehold(householdId);
    clearLinkPromptPending(householdId);
    hasSnapshotRef.current = false;
    setShowSaveLinkCard(false);
    setToken("");
    setSnapshot(null);
    setError("");
    setSettingsOpen(false);
    setSummaryOpen(false);
    setSummaryStale(false);
    setSummaryError("");
    setEditingMemberId("");
    setEditingName("");
    setMemberError("");
    setExpenseFormOpen(false);
    setEditingExpense(null);
    setDetailExpenseId("");
    setConfirmDeleteId("");
    setExpenseActionError("");
    setBreakdownMemberId("");
    setRepaymentFormOpen(false);
    setRepaymentSuggestion(null);
    setRepaymentActionError("");
    setConfirmVoidRepaymentId("");
    setStatus("unavailable");
  }, [householdId]);

  const loadSnapshot = useCallback(
    async (activeToken, isCancelled = () => false) => {
      if (!activeToken) {
        if (!isCancelled()) {
          hasSnapshotRef.current = false;
          setSnapshot(null);
          setStatus("missing_token");
        }
        return;
      }
      setError("");
      setRefreshing(true);
      if (!hasSnapshotRef.current) {
        setStatus("loading");
      }
      try {
        const data = await getHousehold(householdId, activeToken);
        if (isCancelled()) return;
        saveHouseholdLocally({
          household_id: data.household_id,
          name: data.name,
          token: activeToken,
        });
        hasSnapshotRef.current = true;
        setSnapshot(data);
        setStatus("ready");
        setLastRefreshed(new Date().toLocaleTimeString());
      } catch (err) {
        if (isCancelled()) return;
        if (isUnavailableError(err)) {
          transitionToUnavailable();
        } else {
          setError(err.message || "Could not refresh household.");
          if (!hasSnapshotRef.current) setStatus("error");
        }
      } finally {
        if (!isCancelled()) setRefreshing(false);
      }
    },
    [householdId, transitionToUnavailable]
  );

  useEffect(() => {
    let cancelled = false;
    const stored = getSavedToken(householdId);
    if (!stored) return undefined;

    getHousehold(householdId, stored)
      .then((data) => {
        if (cancelled) return;
        saveHouseholdLocally({
          household_id: data.household_id,
          name: data.name,
          token: stored,
        });
        hasSnapshotRef.current = true;
        setSnapshot(data);
        setStatus("ready");
        setLastRefreshed(new Date().toLocaleTimeString());
      })
      .catch((err) => {
        if (cancelled) return;
        if (isUnavailableError(err)) {
          transitionToUnavailable();
        } else {
          setError(err.message || "Could not refresh household.");
          if (!hasSnapshotRef.current) setStatus("error");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [householdId, transitionToUnavailable]);

  // Refresh on tab focus / visibility change when viewing the dashboard
  useEffect(() => {
    if (!token || status !== "ready") return undefined;

    function refreshIfIdle() {
      if (
        expenseFormOpen ||
        expenseBusy ||
        memberBusy ||
        repaymentFormOpen ||
        repaymentBusy ||
        summaryOpen ||
        summaryBusy ||
        settingsOpen ||
        deleteBusy
      ) {
        return;
      }
      loadSnapshot(token);
    }

    function handleVisibility() {
      if (document.visibilityState === "visible") {
        refreshIfIdle();
      }
    }

    window.addEventListener("focus", refreshIfIdle);
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      window.removeEventListener("focus", refreshIfIdle);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [
    token,
    status,
    expenseFormOpen,
    expenseBusy,
    memberBusy,
    repaymentFormOpen,
    repaymentBusy,
    summaryOpen,
    summaryBusy,
    settingsOpen,
    deleteBusy,
    loadSnapshot,
  ]);

  async function handlePasteSubmit(event) {
    event.preventDefault();
    setPasteError("");
    const parsed = parseInviteLinkInput(pastedLink, householdId);
    if (parsed.error) {
      setPasteError(parsed.error);
      return;
    }
    setToken(parsed.token);
    setStatus("loading");
    try {
      const data = await getHousehold(householdId, parsed.token);
      saveHouseholdLocally({
        household_id: data.household_id,
        name: data.name,
        token: parsed.token,
      });
      hasSnapshotRef.current = true;
      setSnapshot(data);
      setStatus("ready");
      setLastRefreshed(new Date().toLocaleTimeString());
    } catch (err) {
      setToken("");
      hasSnapshotRef.current = false;
      if (err.status === 404) {
        setStatus("unavailable");
      } else {
        setStatus("missing_token");
        setPasteError(err.message || "Could not verify invite link.");
      }
    }
  }

  async function handleAddMember(event) {
    event.preventDefault();
    if (memberBusy) return;
    setMemberError("");
    const cleaned = newMemberName.trim();
    if (!cleaned) {
      setMemberError("Enter a roommate name.");
      return;
    }
    setMemberBusy(true);
    try {
      const updated = await addMember(householdId, token, cleaned);
      setSnapshot(updated);
      setNewMemberName("");
      setLastRefreshed(new Date().toLocaleTimeString());
    } catch (err) {
      applyDialogMutationError(err, transitionToUnavailable, (e) =>
        setMemberError(e.message || "Could not add roommate.")
      );
    } finally {
      setMemberBusy(false);
    }
  }

  async function handleSaveRename(memberId) {
    if (memberBusy) return;
    setMemberError("");
    const cleaned = editingName.trim();
    if (!cleaned) {
      setMemberError("Name cannot be blank.");
      return;
    }
    setMemberBusy(true);
    try {
      const updated = await updateMember(householdId, token, memberId, { display_name: cleaned });
      setSnapshot(updated);
      setEditingMemberId("");
      setEditingName("");
      setLastRefreshed(new Date().toLocaleTimeString());
    } catch (err) {
      applyDialogMutationError(err, transitionToUnavailable, (e) =>
        setMemberError(e.message || "Could not rename roommate.")
      );
    } finally {
      setMemberBusy(false);
    }
  }

  async function handleToggleArchive(member) {
    if (memberBusy) return;
    setMemberError("");
    setMemberBusy(true);
    try {
      const updated = await updateMember(householdId, token, member.id, {
        archived: !member.archived_at,
      });
      setSnapshot(updated);
      setLastRefreshed(new Date().toLocaleTimeString());
    } catch (err) {
      applyDialogMutationError(err, transitionToUnavailable, (e) =>
        setMemberError(e.message || "Could not update member status.")
      );
    } finally {
      setMemberBusy(false);
    }
  }

  async function handleSaveExpense(payload) {
    setExpenseBusy(true);
    try {
      const updated = editingExpense
        ? await updateExpense(householdId, token, editingExpense.id, payload)
        : await addExpense(householdId, token, payload);
      setSnapshot(updated);
      setLastRefreshed(new Date().toLocaleTimeString());
      setExpenseFormOpen(false);
      setEditingExpense(null);
      setDetailExpenseId("");
    } catch (err) {
      if (isUnavailableError(err)) {
        transitionToUnavailable();
        return;
      }
      throw err;
    } finally {
      setExpenseBusy(false);
    }
  }

  async function handleConfirmDeleteExpense(expenseId) {
    if (expenseBusy) return;
    setExpenseBusy(true);
    setExpenseActionError("");
    try {
      const updated = await deleteExpense(householdId, token, expenseId);
      setSnapshot(updated);
      setLastRefreshed(new Date().toLocaleTimeString());
      setConfirmDeleteId("");
      setDetailExpenseId("");
    } catch (err) {
      applyDialogMutationError(err, transitionToUnavailable, (e) =>
        setExpenseActionError(e.message || "Could not delete expense.")
      );
    } finally {
      setExpenseBusy(false);
    }
  }

  async function handleConfirmRepayment(payload) {
    setRepaymentBusy(true);
    setRepaymentActionError("");
    try {
      const updated = await recordRepayment(householdId, token, payload);
      const { warnings = [], ...nextSnapshot } = updated;
      setSnapshot(nextSnapshot);
      setRepaymentWarnings(warnings);
      setLastRefreshed(new Date().toLocaleTimeString());
      setRepaymentFormOpen(false);
      setRepaymentSuggestion(null);
    } catch (err) {
      if (isUnavailableError(err)) {
        transitionToUnavailable();
        return;
      }
      throw err;
    } finally {
      setRepaymentBusy(false);
    }
  }

  async function handleConfirmVoidRepayment(repaymentId) {
    if (repaymentBusy) return;
    setRepaymentBusy(true);
    setRepaymentActionError("");
    try {
      const updated = await voidRepayment(householdId, token, repaymentId);
      setSnapshot(updated);
      setRepaymentWarnings([]);
      setConfirmVoidRepaymentId("");
      setLastRefreshed(new Date().toLocaleTimeString());
    } catch (err) {
      applyDialogMutationError(err, transitionToUnavailable, (e) =>
        setRepaymentActionError(e.message || "Could not void repayment.")
      );
    } finally {
      setRepaymentBusy(false);
    }
  }

  const inviteUrl = token ? `${window.location.origin}/h/${householdId}#token=${token}` : "";

  async function handleOpenSummary() {
    if (summaryBusy) return;
    setSummaryBusy(true);
    setSummaryError("");
    setSummaryStale(false);
    try {
      const fresh = await getHousehold(householdId, token);
      saveHouseholdLocally({
        household_id: fresh.household_id,
        name: fresh.name,
        token,
      });
      hasSnapshotRef.current = true;
      setSnapshot(fresh);
      setLastRefreshed(new Date().toLocaleTimeString());
      setSummaryOpen(true);
    } catch (err) {
      applyDialogMutationError(err, transitionToUnavailable, (e) =>
        setSummaryError(e.message || "Could not refresh latest snapshot before opening summary.")
      );
    } finally {
      setSummaryBusy(false);
    }
  }

  function handleRemoveFromDevice() {
    removeSavedHousehold(householdId);
    onNavigate("/");
  }

  async function handleDeleteHousehold() {
    if (deleteBusy) return;
    setDeleteBusy(true);
    setDeleteError("");
    try {
      await deleteHousehold(householdId, token);
      removeSavedHousehold(householdId);
      onNavigate("/");
    } catch (err) {
      if (err.status === 404) {
        removeSavedHousehold(householdId);
        onNavigate("/");
      } else {
        setDeleteError(err.message || "Could not delete household.");
      }
    } finally {
      setDeleteBusy(false);
    }
  }

  if (status === "missing_token") {
    return (
      <main className="page">
        <section className="card">
          <h1>Paste your invite link</h1>
          <p className="muted">
            This browser does not have the private link for household <code>{householdId}</code> yet.
            Ask a roommate for the full invite link and paste it below.
          </p>
          <form onSubmit={handlePasteSubmit}>
            <div style={{ marginBottom: "0.75rem" }}>
              <label htmlFor="invite-link-input">Private invite link</label>
              <input
                id="invite-link-input"
                type="text"
                value={pastedLink}
                onChange={(e) => setPastedLink(e.target.value)}
                placeholder="https://.../h/...#token=..."
              />
            </div>
            {pasteError && (
              <p role="alert" className="error-text">
                {pasteError}
              </p>
            )}
            <div className="row">
              <button type="submit" className="btn-primary">
                Open household
              </button>
              <button type="button" onClick={() => onNavigate("/")}>
                Back to home
              </button>
            </div>
          </form>
        </section>
      </main>
    );
  }

  if (status === "unavailable") {
    return (
      <main className="page">
        <section className="card">
          <h1>Household unavailable</h1>
          <p className="muted">
            This household link is invalid, expired, or was deleted. Recheck the invite link with your roommate.
          </p>
          <div className="row">
            <button type="button" className="btn-primary" onClick={() => onNavigate("/")}>
              Return home
            </button>
            <button
              type="button"
              onClick={() => {
                setPastedLink("");
                setPasteError("");
                setStatus("missing_token");
              }}
            >
              Paste another link
            </button>
          </div>
        </section>
      </main>
    );
  }

  if (status === "loading" && !snapshot) {
    return (
      <main className="page">
        <section className="card" aria-live="polite">
          <p>Loading household...</p>
        </section>
      </main>
    );
  }

  if (status === "error" && !snapshot) {
    return (
      <main className="page">
        <section className="card">
          <h1>Could not load household</h1>
          <p role="alert" className="error-text">
            {error}
          </p>
          <div className="row">
            <button type="button" className="btn-primary" onClick={() => loadSnapshot(token)}>
              Retry
            </button>
            <button type="button" onClick={() => onNavigate("/")}>
              Home
            </button>
          </div>
        </section>
      </main>
    );
  }

  const members = snapshot?.members || [];
  const expenses = snapshot?.expenses || [];
  const repayments = snapshot?.repayments || [];
  const balances = snapshot?.balances || {};
  const memberBreakdowns = snapshot?.member_breakdowns || {};
  const suggestedTransfers = snapshot?.suggested_transfers || [];
  const memberById = new Map(members.map((m) => [m.id, m]));
  const { activeCount, disabled: addExpenseDisabled, reason: addExpenseDisabledReason } =
    getAddExpenseAvailability(members);
  const detailExpense = expenses.find((e) => e.id === detailExpenseId) || null;
  const breakdownMember = memberById.get(breakdownMemberId) || null;
  const breakdownData = breakdownMemberId ? memberBreakdowns[breakdownMemberId] || null : null;

  return (
    <main className="page page-with-sticky">
      <div className="row" style={{ marginBottom: "0.75rem" }}>
        <button type="button" onClick={() => onNavigate("/")}>
          ← Home
        </button>
        <div className="grow" />
        <button type="button" onClick={() => setSettingsOpen(true)}>
          Settings ({members.length}/8)
        </button>
        <button type="button" disabled={refreshing} onClick={() => loadSnapshot(token)}>
          {refreshing ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {error && (
        <section className="card card-warn" role="alert" aria-live="assertive">
          <strong>Offline or server unreachable — stale snapshot</strong>
          <p className="muted" style={{ margin: "0.25rem 0 0.6rem", fontSize: "0.88rem" }}>
            {error} Showing last loaded data{lastRefreshed ? ` (${lastRefreshed})` : ""}. Refresh
            before making changes.
          </p>
          <button type="button" disabled={refreshing} onClick={() => loadSnapshot(token)}>
            {refreshing ? "Retrying..." : "Retry refresh"}
          </button>
        </section>
      )}

      {snapshot.is_sample && (
        <section className="card" style={{ background: "#e0f2fe", borderColor: "#7dd3fc" }}>
          <span className="badge badge-sample">Fictional sample</span>
          <p style={{ margin: "0.35rem 0 0", fontSize: "0.88rem" }}>
            Disposable sample household with fictional Ali, Bilal, and Hina data. Changes here do
            not affect anyone else.
          </p>
        </section>
      )}

      {showSaveLinkCard && !snapshot.is_sample && inviteUrl && (
        <SaveLinkCard
          householdName={snapshot.name}
          inviteUrl={inviteUrl}
          onCopy={() => clearLinkPromptPending(householdId)}
          onDismiss={() => {
            clearLinkPromptPending(householdId);
            setShowSaveLinkCard(false);
          }}
        />
      )}

      <section className="card">
        <div className="row">
          <div className="grow">
            <h1 style={{ marginBottom: "0.2rem" }}>{snapshot.name}</h1>
            <div className="muted">
              ID: <code>{snapshot.household_id}</code>
              {lastRefreshed ? ` · Refreshed ${lastRefreshed}` : ""}
            </div>
          </div>
        </div>

        <div className="row" style={{ marginTop: "0.85rem" }}>
          <button
            type="button"
            disabled={summaryBusy}
            onClick={handleOpenSummary}
          >
            {summaryBusy ? "Refreshing summary..." : "Copy summary"}
          </button>
        </div>

        {summaryError && (
          <div className="card card-warn" role="alert" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
            <p style={{ marginTop: 0, marginBottom: "0.5rem" }}>{summaryError}</p>
            <div className="row">
              <button type="button" onClick={handleOpenSummary}>
                Retry
              </button>
              {snapshot.whatsapp_summary && (
                <button
                  type="button"
                  onClick={() => {
                    setSummaryError("");
                    setSummaryStale(true);
                    setSummaryOpen(true);
                  }}
                >
                  View old cached preview
                </button>
              )}
            </div>
          </div>
        )}
      </section>

      <div className="tablist" role="tablist" aria-label="Household sections">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "expenses"}
          className={`tab-btn ${activeTab === "expenses" ? "tab-btn-active" : ""}`}
          onClick={() => setActiveTab("expenses")}
        >
          Expenses ({expenses.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "balances"}
          className={`tab-btn ${activeTab === "balances" ? "tab-btn-active" : ""}`}
          onClick={() => setActiveTab("balances")}
        >
          Balances ({members.length})
        </button>
      </div>

      {activeTab === "expenses" ? (
        <section className="card" role="tabpanel" aria-label="Expenses">
          <div className="row" style={{ marginBottom: "0.5rem" }}>
            <h2 className="grow" style={{ marginBottom: 0 }}>
              Expenses ({expenses.length})
            </h2>
            <span className="muted">Total {formatPkr(snapshot.total_expenses_paisa || 0)}</span>
          </div>

          {expenses.length === 0 ? (
            <p className="muted" style={{ marginBottom: 0 }}>
              No expenses yet — add your first shared cost.
            </p>
          ) : (
            <ul className="list-plain">
              {[...expenses].reverse().map((exp) => {
                const payerName = memberById.get(exp.payer_id)?.display_name || "Unknown";
                const partNames = exp.shares
                  .map((s) => memberById.get(s.member_id)?.display_name || "Unknown")
                  .join(", ");
                return (
                  <li key={exp.id} className="member-item">
                    <button
                      type="button"
                      className="expense-card-btn"
                      onClick={() => {
                        setConfirmDeleteId("");
                        setExpenseActionError("");
                        setDetailExpenseId(exp.id);
                      }}
                    >
                      <div className="row">
                        <strong className="grow" style={{ textAlign: "left" }}>
                          {exp.title}
                        </strong>
                        <strong className="amount-end">{formatPkr(exp.amount_paisa)}</strong>
                      </div>
                      <div className="muted" style={{ textAlign: "left", marginTop: "0.2rem" }}>
                        {exp.expense_date} · Paid by {payerName}
                      </div>
                      <div className="muted" style={{ textAlign: "left", fontSize: "0.84rem" }}>
                        Shared by: {partNames}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      ) : (
        <div role="tabpanel" aria-label="Balances">
          <section className="card">
            <h2 style={{ marginBottom: "0.4rem" }}>Net balances</h2>
            <p className="muted" style={{ marginTop: 0, fontSize: "0.86rem" }}>
              Tap a roommate to see &ldquo;Why do I owe this?&rdquo;. Sum of all balances is PKR 0.
            </p>
            <ul className="list-plain">
              {members.map((member) => {
                const bal = balances[member.id] ?? 0;
                return (
                  <li key={member.id} className="member-item">
                    <button
                      type="button"
                      className="expense-card-btn"
                      onClick={() => setBreakdownMemberId(member.id)}
                    >
                      <div className="row">
                        <div className="grow" style={{ textAlign: "left" }}>
                          <strong>{member.display_name}</strong>{" "}
                          {member.archived_at && <span className="badge">Archived</span>}
                        </div>
                        <span className="amount-end" style={{ fontWeight: 600 }}>
                          {formatBalanceLabel(bal)}
                        </span>
                      </div>
                      <div className="muted" style={{ textAlign: "left", fontSize: "0.82rem", marginTop: "0.15rem" }}>
                        Tap for breakdown
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>

          <section className="card" aria-labelledby="suggested-transfers-heading">
            <div className="row" style={{ marginBottom: "0.4rem" }}>
              <h2 id="suggested-transfers-heading" className="grow" style={{ marginBottom: 0 }}>
                Suggested transfers
              </h2>
              <button
                type="button"
                disabled={members.length < 2}
                onClick={() => {
                  setRepaymentSuggestion(null);
                  setRepaymentFormOpen(true);
                }}
              >
                Record a repayment
              </button>
            </div>
            <p className="muted" style={{ marginTop: 0, fontSize: "0.85rem" }}>
              Ordered by sender join order. Suggestions net balances across the whole household and
              can route between people who did not share an expense.
            </p>

            {repaymentWarnings.length > 0 && (
              <div className="card card-warn" style={{ marginBottom: "0.75rem" }}>
                <div className="row" style={{ marginBottom: "0.25rem" }}>
                  <strong className="grow">Repayment recorded with note</strong>
                  <button type="button" onClick={() => setRepaymentWarnings([])}>
                    Dismiss
                  </button>
                </div>
                <ul className="list-plain">
                  {repaymentWarnings.map((w) => (
                    <li key={w} style={{ fontSize: "0.86rem", padding: "0.1rem 0" }}>
                      {w}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {suggestedTransfers.length === 0 ? (
              <p className="muted" style={{ marginBottom: 0 }}>
                <strong>All settled</strong> — everyone is even, no transfers needed.
              </p>
            ) : (
              <ul className="list-plain">
                {suggestedTransfers.map((transfer, idx) => {
                  const senderName = memberById.get(transfer.sender_id)?.display_name || "Unknown";
                  const recipientName =
                    memberById.get(transfer.recipient_id)?.display_name || "Unknown";
                  return (
                    <li
                      key={`${transfer.sender_id}-${transfer.recipient_id}-${idx}`}
                      className="member-item"
                    >
                      <button
                        type="button"
                        className="expense-card-btn"
                        onClick={() => {
                          setRepaymentSuggestion(transfer);
                          setRepaymentFormOpen(true);
                        }}
                      >
                        <div className="row">
                          <strong className="grow" style={{ textAlign: "left" }}>
                            {senderName} → {recipientName}
                          </strong>
                          <strong className="amount-end">{formatPkr(transfer.amount_paisa)}</strong>
                        </div>
                        <div className="muted" style={{ textAlign: "left", fontSize: "0.82rem", marginTop: "0.15rem" }}>
                          Tap to record this repayment (recorded only)
                        </div>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <section className="card" aria-labelledby="repayments-heading">
            <div className="row" style={{ marginBottom: "0.4rem" }}>
              <h2 id="repayments-heading" className="grow" style={{ marginBottom: 0 }}>
                Recorded repayments ({repayments.length})
              </h2>
              <span className="muted">
                Total {formatPkr(snapshot.total_repayments_paisa || 0)}
              </span>
            </div>
            <p className="muted" style={{ marginTop: 0, fontSize: "0.85rem" }}>
              Recorded only — no money moves. Void a mistake rather than editing it.
            </p>

            {repaymentActionError && (
              <p role="alert" className="error-text">
                {repaymentActionError}
              </p>
            )}

            {repayments.length === 0 ? (
              <p className="muted" style={{ marginBottom: 0 }}>
                No repayments recorded yet.
              </p>
            ) : (
              <ul className="list-plain">
                {[...repayments].reverse().map((rep) => {
                  const senderName = memberById.get(rep.sender_id)?.display_name || "Unknown";
                  const recipientName = memberById.get(rep.recipient_id)?.display_name || "Unknown";
                  const isConfirming = confirmVoidRepaymentId === rep.id;
                  return (
                    <li key={rep.id} className="member-item">
                      <div className="row">
                        <div className="grow">
                          <strong>
                            {senderName} → {recipientName}
                          </strong>
                          <div className="muted" style={{ fontSize: "0.84rem" }}>
                            {rep.payment_date} · Recorded only
                          </div>
                        </div>
                        <strong className="amount-end">{formatPkr(rep.amount_paisa)}</strong>
                        {!isConfirming && (
                          <button
                            type="button"
                            className="btn-danger"
                            disabled={repaymentBusy}
                            onClick={() => {
                              setRepaymentActionError("");
                              setConfirmVoidRepaymentId(rep.id);
                            }}
                          >
                            Void
                          </button>
                        )}
                      </div>

                      {isConfirming && (
                        <div className="card card-warn" style={{ marginTop: "0.6rem", marginBottom: 0 }}>
                          <p style={{ marginTop: 0, marginBottom: "0.5rem", fontSize: "0.9rem" }}>
                            Void this repayment? Its balance effect will be reversed immediately.
                          </p>
                          <div className="row">
                            <button
                              type="button"
                              className="btn-danger"
                              disabled={repaymentBusy}
                              onClick={() => handleConfirmVoidRepayment(rep.id)}
                            >
                              {repaymentBusy ? "Voiding..." : "Confirm void"}
                            </button>
                            <button
                              type="button"
                              disabled={repaymentBusy}
                              onClick={() => setConfirmVoidRepaymentId("")}
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </div>
      )}

      <div className="sticky-cta-bar">
        {addExpenseDisabled && (
          <div
            className="card card-warn"
            role="status"
            style={{ marginBottom: "0.5rem", padding: "0.65rem 0.85rem" }}
          >
            <div className="row">
              <p className="grow" style={{ margin: 0, fontSize: "0.88rem" }}>
                {addExpenseDisabledReason}
              </p>
              <button type="button" onClick={() => setSettingsOpen(true)}>
                Open Settings
              </button>
            </div>
          </div>
        )}
        <button
          type="button"
          className="btn-primary btn-full"
          disabled={addExpenseDisabled}
          onClick={() => {
            setEditingExpense(null);
            setExpenseFormOpen(true);
          }}
        >
          + Add expense
        </button>
      </div>

      {breakdownMember && breakdownData && !detailExpense && !expenseFormOpen && !repaymentFormOpen && (
        <MemberBreakdownDialog
          member={breakdownMember}
          breakdown={breakdownData}
          dashboardBalance={balances[breakdownMember.id] ?? 0}
          onOpenExpense={(expenseId) => {
            setConfirmDeleteId("");
            setExpenseActionError("");
            setDetailExpenseId(expenseId);
          }}
          onClose={() => setBreakdownMemberId("")}
        />
      )}

      {detailExpense && !expenseFormOpen && (
        <ExpenseDetailDialog
          expense={detailExpense}
          memberById={memberById}
          busy={expenseBusy}
          actionError={expenseActionError}
          confirmDelete={confirmDeleteId === detailExpense.id}
          onEdit={() => {
            setEditingExpense(detailExpense);
            setExpenseFormOpen(true);
          }}
          onAskDelete={() => setConfirmDeleteId(detailExpense.id)}
          onCancelDelete={() => setConfirmDeleteId("")}
          onConfirmDelete={() => handleConfirmDeleteExpense(detailExpense.id)}
          onClose={() => setDetailExpenseId("")}
        />
      )}

      {expenseFormOpen && (
        <ExpenseDialog
          members={members}
          expense={editingExpense}
          busy={expenseBusy}
          onSave={handleSaveExpense}
          onCancel={() => {
            setExpenseFormOpen(false);
            setEditingExpense(null);
          }}
        />
      )}

      {repaymentFormOpen && (
        <RepaymentDialog
          members={members}
          balances={balances}
          initialSuggestion={repaymentSuggestion}
          busy={repaymentBusy}
          onConfirm={handleConfirmRepayment}
          onCancel={() => {
            setRepaymentFormOpen(false);
            setRepaymentSuggestion(null);
          }}
        />
      )}

      {summaryOpen && (
        <SummaryDialog
          summaryText={snapshot.whatsapp_summary || ""}
          snapshotPkt={snapshot.snapshot_pkt || ""}
          isStale={summaryStale}
          onClose={() => {
            setSummaryOpen(false);
            setSummaryStale(false);
          }}
        />
      )}

      {settingsOpen && (
        <HouseholdSettingsDialog
          householdName={snapshot.name}
          members={members}
          activeCount={activeCount}
          inviteUrl={inviteUrl}
          memberBusy={memberBusy}
          memberError={memberError}
          newMemberName={newMemberName}
          editingMemberId={editingMemberId}
          editingName={editingName}
          deleteBusy={deleteBusy}
          deleteError={deleteError}
          onNewMemberNameChange={setNewMemberName}
          onAddMember={handleAddMember}
          onStartRename={(member) => {
            setMemberError("");
            setEditingMemberId(member.id);
            setEditingName(member.display_name);
          }}
          onEditingNameChange={setEditingName}
          onSaveRename={handleSaveRename}
          onCancelRename={() => {
            setEditingMemberId("");
            setEditingName("");
            setMemberError("");
          }}
          onToggleArchive={handleToggleArchive}
          onRemoveFromDevice={handleRemoveFromDevice}
          onDeleteHousehold={handleDeleteHousehold}
          onClose={() => setSettingsOpen(false)}
        />
      )}
    </main>
  );
}
