import { useEffect, useState } from "react";
import { checkHealth, createHousehold, createSampleHousehold } from "../services/api";
import {
  listSavedHouseholds,
  removeSavedHousehold,
  saveHouseholdLocally,
} from "../services/storage";

export default function LandingScreen({ onNavigate }) {
  const [health, setHealth] = useState("Checking...");
  const [savedHouseholds, setSavedHouseholds] = useState(() => listSavedHouseholds());
  const [householdName, setHouseholdName] = useState("");
  const [members, setMembers] = useState(["", "", ""]);
  const [submitting, setSubmitting] = useState(false);
  const [sampleBusy, setSampleBusy] = useState(false);
  const [sampleError, setSampleError] = useState("");
  const [error, setError] = useState("");
  const [created, setCreated] = useState(null);
  const [copied, setCopied] = useState("idle");

  useEffect(() => {
    let active = true;
    checkHealth()
      .then((data) => {
        if (active) setHealth(data.status === "ok" ? "API connected (ok)" : "Unexpected status");
      })
      .catch(() => {
        if (active) setHealth("API unreachable");
      });
    return () => {
      active = false;
    };
  }, []);

  function updateMember(index, value) {
    setMembers((prev) => prev.map((m, i) => (i === index ? value : m)));
  }

  function addMemberRow() {
    if (members.length < 8) {
      setMembers((prev) => [...prev, ""]);
    }
  }

  function removeMemberRow(index) {
    if (members.length > 2) {
      setMembers((prev) => prev.filter((_, i) => i !== index));
    }
  }

  function handleForgetDeviceHousehold(householdId) {
    removeSavedHousehold(householdId);
    setSavedHouseholds(listSavedHouseholds());
  }

  async function handleTrySample() {
    if (sampleBusy || submitting) return;
    setSampleError("");
    setSampleBusy(true);
    try {
      const body = await createSampleHousehold();
      saveHouseholdLocally({
        household_id: body.household_id,
        name: body.name,
        token: body.token,
      });
      setSavedHouseholds(listSavedHouseholds());
      onNavigate(`/h/${body.household_id}`);
    } catch (err) {
      setSampleError(err.message || "Could not create sample household.");
    } finally {
      setSampleBusy(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (submitting || sampleBusy) return;
    setError("");
    setCopied("idle");

    const trimmedName = householdName.trim();
    const cleanedMembers = members.map((m) => m.trim()).filter(Boolean);
    if (!trimmedName) {
      setError("Enter a household name.");
      return;
    }
    if (cleanedMembers.length < 2) {
      setError("Enter at least 2 roommate names.");
      return;
    }

    setSubmitting(true);
    try {
      const body = await createHousehold(trimmedName, cleanedMembers);
      saveHouseholdLocally({
        household_id: body.household_id,
        name: body.name,
        token: body.token,
      });
      setSavedHouseholds(listSavedHouseholds());
      setCreated(body);
    } catch (err) {
      setError(err.message || "Could not create household.");
    } finally {
      setSubmitting(false);
    }
  }

  const inviteUrl = created
    ? `${window.location.origin}/h/${created.household_id}#token=${created.token}`
    : "";

  async function handleCopyInvite() {
    if (!inviteUrl) return;
    try {
      if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") {
        throw new Error("Clipboard unavailable");
      }
      await navigator.clipboard.writeText(inviteUrl);
      setCopied("copied");
    } catch {
      setCopied("manual");
    }
  }

  return (
    <main className="page">
      <header style={{ marginBottom: "1rem" }}>
        <h1>HostelSplit</h1>
        <p className="muted" style={{ margin: "0.25rem 0" }}>
          Shared expense tracking; no money moves here.
        </p>
        <p className="muted" style={{ margin: 0 }}>
          <strong>Backend health:</strong> {health}
        </p>
      </header>

      <section className="card" aria-labelledby="sample-household-heading">
        <h2 id="sample-household-heading" style={{ fontSize: "1.05rem", marginBottom: "0.35rem" }}>
          Explore with sample data
        </h2>
        <p className="muted" style={{ marginTop: 0, fontSize: "0.88rem" }}>
          Creates a separate disposable fictional Ali, Bilal, and Hina household so you can try
          splits, explanations, repayments, and summary export safely.
        </p>
        {sampleError && (
          <p role="alert" className="error-text">
            {sampleError}
          </p>
        )}
        <button
          type="button"
          disabled={sampleBusy || submitting}
          onClick={handleTrySample}
        >
          {sampleBusy ? "Creating sample..." : "Try a sample household"}
        </button>
      </section>

      <section className="card" aria-labelledby="saved-households-heading">
        <h2 id="saved-households-heading">Households on this device</h2>
        {savedHouseholds.length === 0 ? (
          <p className="muted" style={{ marginBottom: 0 }}>
            No saved households on this browser yet. Create one below or open an invite link.
          </p>
        ) : (
          <ul className="list-plain">
            {savedHouseholds.map((item) => (
              <li key={item.household_id} className="member-item row">
                <div className="grow">
                  <div style={{ fontWeight: 600 }}>{item.name}</div>
                  <div className="muted">ID: {item.household_id}</div>
                </div>
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => onNavigate(`/h/${item.household_id}`)}
                >
                  Open
                </button>
                <button
                  type="button"
                  aria-label={`Remove ${item.name} from this device`}
                  onClick={() => handleForgetDeviceHousehold(item.household_id)}
                >
                  Forget
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="muted" style={{ marginBottom: 0, marginTop: "0.75rem", fontSize: "0.82rem" }}>
          Stored in this browser&apos;s localStorage for convenience (not a secure vault).
        </p>
      </section>

      {created && (
        <section className="card card-success" aria-live="polite">
          <h2>Household created — save your link</h2>
          <p>
            Anyone with your private link can view and edit <strong>{created.name}</strong>. Your
            browser saves this link in localStorage for convenience (not a secure vault). Save it
            outside one browser — there is no account recovery if lost.
          </p>
          <code className="wrap-code">{inviteUrl}</code>
          <div className="row" style={{ marginTop: "0.75rem" }}>
            <button type="button" onClick={handleCopyInvite}>
              {copied === "copied" ? "Copied link" : "Copy invite link"}
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={() => onNavigate(`/h/${created.household_id}`)}
            >
              Open dashboard
            </button>
          </div>
          {copied === "manual" && (
            <p className="muted" style={{ marginBottom: 0, marginTop: "0.45rem", fontSize: "0.84rem" }}>
              Clipboard unavailable — select and copy the invite link above manually.
            </p>
          )}
        </section>
      )}

      <section className="card" aria-labelledby="create-household-heading">
        <h2 id="create-household-heading">Create Household</h2>
        <p className="muted">
          Anyone with your private link can view and edit this household. Your browser saves the link
          in localStorage for convenience (not a secure vault), and there is no recovery if lost.
          Use nicknames; do not enter bank details.
        </p>

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: "1rem" }}>
            <label htmlFor="household-name">Household name</label>
            <input
              id="household-name"
              type="text"
              maxLength={60}
              value={householdName}
              onChange={(e) => setHouseholdName(e.target.value)}
              placeholder="e.g. Flat 4B"
            />
          </div>

          <fieldset style={{ border: "1px solid var(--border)", borderRadius: "8px", padding: "0.75rem", margin: "0 0 1rem" }}>
            <legend style={{ fontWeight: 600 }}>Roommates (2–8)</legend>
            {members.map((member, index) => (
              <div key={index} className="row-nowrap" style={{ marginBottom: "0.5rem" }}>
                <input
                  type="text"
                  maxLength={40}
                  aria-label={`Roommate ${index + 1}`}
                  value={member}
                  onChange={(e) => updateMember(index, e.target.value)}
                  placeholder={`Roommate ${index + 1}`}
                  className="grow"
                />
                {members.length > 2 && (
                  <button type="button" onClick={() => removeMemberRow(index)}>
                    Remove
                  </button>
                )}
              </div>
            ))}
            {members.length < 8 && (
              <button type="button" onClick={addMemberRow}>
                + Add roommate
              </button>
            )}
          </fieldset>

          {error && (
            <p role="alert" className="error-text">
              {error}
            </p>
          )}

          <button type="submit" disabled={submitting} className="btn-primary btn-full">
            {submitting ? "Creating..." : "Create household"}
          </button>
        </form>
      </section>
    </main>
  );
}
