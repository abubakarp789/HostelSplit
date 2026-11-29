import { useEffect, useRef, useState } from "react";
import SavedHouseholdsCard from "../components/SavedHouseholdsCard";
import SaveLinkCard from "../components/SaveLinkCard";
import { checkHealth, createHousehold, createSampleHousehold } from "../services/api";
import {
  clearLinkPromptPending,
  listSavedHouseholds,
  markLinkPromptPending,
  removeSavedHousehold,
  saveHouseholdLocally,
} from "../services/storage";

export default function LandingScreen({ onNavigate }) {
  const nextRowIdRef = useRef(4);
  const [healthWarning, setHealthWarning] = useState(false);
  const [savedHouseholds, setSavedHouseholds] = useState(() => listSavedHouseholds());
  const [householdName, setHouseholdName] = useState("");
  const [members, setMembers] = useState(() => [
    { id: "m-1", name: "" },
    { id: "m-2", name: "" },
    { id: "m-3", name: "" },
  ]);
  const [submitting, setSubmitting] = useState(false);
  const [sampleBusy, setSampleBusy] = useState(false);
  const [sampleError, setSampleError] = useState("");
  const [error, setError] = useState("");
  const [created, setCreated] = useState(null);

  useEffect(() => {
    let active = true;
    checkHealth({ checkDb: false })
      .then((data) => {
        if (active) setHealthWarning(data?.status !== "ok");
      })
      .catch(() => {
        if (active) setHealthWarning(true);
      });
    return () => {
      active = false;
    };
  }, []);

  function updateMember(rowId, value) {
    setMembers((prev) => prev.map((m) => (m.id === rowId ? { ...m, name: value } : m)));
  }

  function addMemberRow() {
    if (members.length < 8) {
      const nextId = `m-${nextRowIdRef.current++}`;
      setMembers((prev) => [...prev, { id: nextId, name: "" }]);
    }
  }

  function removeMemberRow(rowId) {
    if (members.length > 2) {
      setMembers((prev) => prev.filter((m) => m.id !== rowId));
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

    const trimmedName = householdName.trim();
    const cleanedMembers = members.map((m) => m.name.trim()).filter(Boolean);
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
      markLinkPromptPending(body.household_id);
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

  return (
    <main className="page">
      <header style={{ marginBottom: "1rem" }}>
        <h1>HostelSplit</h1>
        <p className="muted" style={{ margin: "0.25rem 0" }}>
          Shared expense tracking; no money moves here.
        </p>
        {healthWarning && (
          <p
            role="alert"
            className="card card-warn"
            style={{ marginTop: "0.6rem", marginBottom: 0, fontSize: "0.88rem" }}
          >
            Service may be waking up or temporarily unreachable. Please try again in a moment.
          </p>
        )}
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

      <SavedHouseholdsCard
        households={savedHouseholds}
        onOpen={(id) => onNavigate(`/h/${id}`)}
        onForget={handleForgetDeviceHousehold}
      />

      {created && (
        <SaveLinkCard
          householdName={created.name}
          inviteUrl={inviteUrl}
          onCopy={() => clearLinkPromptPending(created.household_id)}
          onOpenDashboard={() => onNavigate(`/h/${created.household_id}`)}
          onDismiss={() => {
            clearLinkPromptPending(created.household_id);
            setCreated(null);
          }}
        />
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
              <div key={member.id} className="row-nowrap" style={{ marginBottom: "0.5rem" }}>
                <input
                  type="text"
                  maxLength={40}
                  aria-label={`Roommate ${index + 1}`}
                  value={member.name}
                  onChange={(e) => updateMember(member.id, e.target.value)}
                  placeholder={`Roommate ${index + 1}`}
                  className="grow"
                />
                {members.length > 2 && (
                  <button type="button" onClick={() => removeMemberRow(member.id)}>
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
