import { useRef, useState } from "react";
import { copyTextToClipboard } from "../utils/clipboard";
import useDialogA11y from "../utils/useDialogA11y";

export default function HouseholdSettingsDialog({
  householdName,
  members,
  activeCount,
  inviteUrl,
  memberBusy,
  memberError,
  newMemberName,
  editingMemberId,
  editingName,
  deleteBusy,
  deleteError,
  onNewMemberNameChange,
  onAddMember,
  onStartRename,
  onEditingNameChange,
  onSaveRename,
  onCancelRename,
  onToggleArchive,
  onRemoveFromDevice,
  onDeleteHousehold,
  onClose,
}) {
  const panelRef = useRef(null);
  const [showInvite, setShowInvite] = useState(false);
  const [copiedInvite, setCopiedInvite] = useState("idle");
  const [confirmDelete, setConfirmDelete] = useState(false);
  useDialogA11y(panelRef, onClose, deleteBusy || memberBusy);

  async function handleCopyInvite() {
    const result = await copyTextToClipboard(inviteUrl);
    setCopiedInvite(result);
    if (result === "manual") {
      setShowInvite(true);
    }
  }

  return (
    <div
      className="dialog-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="settings-dialog-title"
    >
      <div className="dialog-panel page" ref={panelRef} tabIndex={-1}>
        <div className="row" style={{ marginBottom: "0.75rem" }}>
          <div className="grow">
            <h1 id="settings-dialog-title" style={{ marginBottom: "0.15rem" }}>
              Household settings
            </h1>
            <div className="muted">{householdName}</div>
          </div>
          <button type="button" disabled={deleteBusy} onClick={onClose}>
            Close
          </button>
        </div>

        <section className="card" aria-labelledby="settings-members-heading">
          <div className="row" style={{ marginBottom: "0.5rem" }}>
            <h2 id="settings-members-heading" className="grow" style={{ marginBottom: 0 }}>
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
                        onChange={(e) => onEditingNameChange(e.target.value)}
                        className="grow"
                      />
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={memberBusy}
                        onClick={() => onSaveRename(member.id)}
                      >
                        Save
                      </button>
                      <button type="button" disabled={memberBusy} onClick={onCancelRename}>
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
                        onClick={() => onStartRename(member)}
                      >
                        Rename
                      </button>
                      <button
                        type="button"
                        className={isArchived ? "" : "btn-danger"}
                        disabled={memberBusy}
                        onClick={() => onToggleArchive(member)}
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
            <form
              onSubmit={onAddMember}
              style={{ marginTop: "1rem", borderTop: "1px solid var(--border)", paddingTop: "0.85rem" }}
            >
              <label htmlFor="settings-new-member-name">Add roommate</label>
              <div className="row">
                <input
                  id="settings-new-member-name"
                  type="text"
                  maxLength={40}
                  value={newMemberName}
                  onChange={(e) => onNewMemberNameChange(e.target.value)}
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

        <section className="card" aria-labelledby="settings-privacy-heading">
          <h2 id="settings-privacy-heading" style={{ fontSize: "1.05rem", marginBottom: "0.5rem" }}>
            Share access &amp; privacy
          </h2>
          <p className="muted" style={{ marginTop: 0, fontSize: "0.88rem" }}>
            Anyone with your private link can view and edit this household. Your browser saves the
            link in localStorage for convenience (not a secure vault). Save the link outside one
            browser — there is no account recovery if lost. Use nicknames; do not enter bank details.
          </p>

          <div className="row">
            <button type="button" className="btn-primary" onClick={handleCopyInvite}>
              {copiedInvite === "copied" ? "Copied household link" : "Copy household link"}
            </button>
            <button
              type="button"
              onClick={() => {
                setCopiedInvite("idle");
                setShowInvite((v) => !v);
              }}
            >
              {showInvite ? "Hide invite link" : "Reveal invite link"}
            </button>
            <button type="button" onClick={onRemoveFromDevice}>
              Remove from this device
            </button>
          </div>

          {copiedInvite === "copied" && (
            <p role="status" className="success-text" style={{ marginBottom: 0, marginTop: "0.6rem", fontSize: "0.88rem" }}>
              Household link copied to clipboard.
            </p>
          )}

          {showInvite && (
            <div className="card card-warn" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
              <code className="wrap-code">{inviteUrl}</code>
              {copiedInvite === "manual" && (
                <p className="muted" style={{ marginBottom: 0, marginTop: "0.4rem", fontSize: "0.84rem" }}>
                  Clipboard unavailable — select and copy the link text above manually.
                </p>
              )}
            </div>
          )}
        </section>

        <section
          className="card"
          style={{ marginTop: "1.75rem", borderColor: "#f3c6c2" }}
          aria-labelledby="settings-danger-heading"
        >
          <h2 id="settings-danger-heading" style={{ fontSize: "1.05rem", color: "var(--danger)" }}>
            Delete household
          </h2>
          <p className="muted" style={{ marginTop: 0, fontSize: "0.86rem" }}>
            Removes this household from HostelSplit so invite links return &ldquo;Household
            unavailable&rdquo;. Deletion is app-level, not a promise about immediate cloud backup
            erasure.
          </p>

          {deleteError && (
            <p role="alert" className="error-text">
              {deleteError}
            </p>
          )}

          {confirmDelete ? (
            <div className="card card-warn" style={{ marginBottom: 0 }}>
              <p style={{ marginTop: 0 }}>
                Delete <strong>{householdName}</strong> for everyone?
              </p>
              <div className="row">
                <button
                  type="button"
                  className="btn-danger"
                  disabled={deleteBusy}
                  onClick={onDeleteHousehold}
                >
                  {deleteBusy ? "Deleting..." : "Confirm delete household"}
                </button>
                <button type="button" disabled={deleteBusy} onClick={() => setConfirmDelete(false)}>
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <button
              type="button"
              className="btn-danger"
              disabled={deleteBusy}
              onClick={() => setConfirmDelete(true)}
            >
              Delete household
            </button>
          )}
        </section>
      </div>
    </div>
  );
}
