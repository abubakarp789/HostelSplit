import { useCallback, useEffect, useRef, useState } from "react";
import { addMember, getHousehold, updateMember } from "../services/api";
import {
  getSavedToken,
  parseInviteLinkInput,
  removeSavedHousehold,
  saveHouseholdLocally,
} from "../services/storage";

export default function HouseholdScreen({ householdId, onNavigate }) {
  const [token, setToken] = useState(() => getSavedToken(householdId));
  const [snapshot, setSnapshot] = useState(null);
  const [status, setStatus] = useState(() => (getSavedToken(householdId) ? "loading" : "missing_token"));
  const [error, setError] = useState("");
  const [lastRefreshed, setLastRefreshed] = useState("");
  const hasSnapshotRef = useRef(false);

  // Missing-token prompt state
  const [pastedLink, setPastedLink] = useState("");
  const [pasteError, setPasteError] = useState("");

  // Share panel state
  const [showInvite, setShowInvite] = useState(false);
  const [copiedInvite, setCopiedInvite] = useState(false);

  // Add/edit member state
  const [newMemberName, setNewMemberName] = useState("");
  const [memberBusy, setMemberBusy] = useState(false);
  const [memberError, setMemberError] = useState("");
  const [editingMemberId, setEditingMemberId] = useState("");
  const [editingName, setEditingName] = useState("");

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
        if (err.status === 404) {
          removeSavedHousehold(householdId);
          hasSnapshotRef.current = false;
          setToken("");
          setSnapshot(null);
          setStatus("unavailable");
        } else {
          setError(err.message || "Could not refresh household.");
          if (!hasSnapshotRef.current) setStatus("error");
        }
      }
    },
    [householdId]
  );

  useEffect(() => {
    let cancelled = false;
    hasSnapshotRef.current = false;
    const stored = getSavedToken(householdId);
    setToken(stored);
    setSnapshot(null);
    setError("");
    setShowInvite(false);
    setEditingMemberId("");
    setMemberError("");

    if (stored) {
      setStatus("loading");
      loadSnapshot(stored, () => cancelled);
    } else {
      setStatus("missing_token");
    }
    return () => {
      cancelled = true;
    };
  }, [householdId, loadSnapshot]);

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
      setSnapshot(data);
      setStatus("ready");
      setLastRefreshed(new Date().toLocaleTimeString());
    } catch (err) {
      setToken("");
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
      setMemberError(err.message || "Could not add roommate.");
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
      setMemberError(err.message || "Could not rename roommate.");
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
      setMemberError(err.message || "Could not update member status.");
    } finally {
      setMemberBusy(false);
    }
  }

  const inviteUrl = token ? `${window.location.origin}/h/${householdId}#token=${token}` : "";

  async function handleCopyInvite() {
    if (!inviteUrl) return;
    try {
      await navigator.clipboard.writeText(inviteUrl);
      setCopiedInvite(true);
    } catch {
      setCopiedInvite(false);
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
        <section className="card">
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
  const activeCount = members.filter((m) => !m.archived_at).length;

  return (
    <main className="page">
      <div className="row" style={{ marginBottom: "0.75rem" }}>
        <button type="button" onClick={() => onNavigate("/")}>
          ← Home
        </button>
        <div className="grow" />
        <button type="button" onClick={() => loadSnapshot(token)}>
          Refresh
        </button>
      </div>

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

        {error && (
          <p role="alert" className="error-text" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
            {error}
          </p>
        )}

        <div style={{ marginTop: "0.85rem" }}>
          <button
            type="button"
            onClick={() => {
              setCopiedInvite(false);
              setShowInvite((v) => !v);
            }}
          >
            {showInvite ? "Hide invite link" : "Share invite link"}
          </button>
        </div>

        {showInvite && (
          <div className="card card-warn" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
            <p style={{ marginTop: 0, fontSize: "0.9rem" }}>
              Anyone with this private link can view and edit this household.
            </p>
            <code className="wrap-code">{inviteUrl}</code>
            <div className="row" style={{ marginTop: "0.6rem" }}>
              <button type="button" onClick={handleCopyInvite}>
                {copiedInvite ? "Copied link" : "Copy link"}
              </button>
            </div>
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="members-heading">
        <div className="row" style={{ marginBottom: "0.5rem" }}>
          <h2 id="members-heading" className="grow" style={{ marginBottom: 0 }}>
            Members ({members.length}/8 lifetime)
          </h2>
          <span className="badge">{activeCount} active</span>
        </div>

        {memberError && (
          <p role="alert" className="error-text">
            {memberError}
          </p>
        )}

        <ul className="list-plain">
          {members.map((member) => {
            const isEditing = editingMemberId === member.id;
            const isArchived = Boolean(member.archived_at);
            return (
              <li key={member.id} className="member-item">
                {isEditing ? (
                  <div className="row">
                    <input
                      type="text"
                      maxLength={40}
                      aria-label={`Rename ${member.display_name}`}
                      value={editingName}
                      onChange={(e) => setEditingName(e.target.value)}
                      className="grow"
                    />
                    <button
                      type="button"
                      className="btn-primary"
                      disabled={memberBusy}
                      onClick={() => handleSaveRename(member.id)}
                    >
                      Save
                    </button>
                    <button
                      type="button"
                      disabled={memberBusy}
                      onClick={() => {
                        setEditingMemberId("");
                        setEditingName("");
                        setMemberError("");
                      }}
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <div className="row">
                    <div className="grow">
                      <span style={{ fontWeight: 600 }}>{member.display_name}</span>{" "}
                      <span className="muted">#{member.join_order}</span>{" "}
                      {isArchived && <span className="badge">Archived</span>}
                    </div>
                    <button
                      type="button"
                      disabled={memberBusy}
                      onClick={() => {
                        setMemberError("");
                        setEditingMemberId(member.id);
                        setEditingName(member.display_name);
                      }}
                    >
                      Rename
                    </button>
                    <button
                      type="button"
                      className={isArchived ? "" : "btn-danger"}
                      disabled={memberBusy}
                      onClick={() => handleToggleArchive(member)}
                    >
                      {isArchived ? "Restore" : "Archive"}
                    </button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>

        {members.length < 8 ? (
          <form onSubmit={handleAddMember} style={{ marginTop: "1rem", borderTop: "1px solid var(--border)", paddingTop: "0.85rem" }}>
            <label htmlFor="new-member-name">Add roommate</label>
            <div className="row">
              <input
                id="new-member-name"
                type="text"
                maxLength={40}
                value={newMemberName}
                onChange={(e) => setNewMemberName(e.target.value)}
                placeholder="e.g. Sana"
                className="grow"
              />
              <button type="submit" className="btn-primary" disabled={memberBusy}>
                Add
              </button>
            </div>
          </form>
        ) : (
          <p className="muted" style={{ marginTop: "0.85rem", marginBottom: 0 }}>
            8-member lifetime cap reached.
          </p>
        )}
      </section>
    </main>
  );
}
