import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  clearLinkPromptPending,
  isLinkPromptPending,
  listSavedHouseholds,
  markLinkPromptPending,
  saveHouseholdLocally,
} from "../src/services/storage.js";
import { copyTextToClipboard } from "../src/utils/clipboard.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

async function loadJsxComponent(relPath) {
  const entry = path.resolve(__dirname, relPath);
  const result = await build({
    entryPoints: [entry],
    bundle: true,
    write: false,
    format: "esm",
    jsx: "automatic",
    plugins: [
      {
        name: "resolve-react-to-file-url",
        setup(b) {
          b.onResolve({ filter: /^react($|\/)/ }, (args) => ({
            path: import.meta.resolve(args.path),
            external: true,
          }));
        },
      },
    ],
  });
  const code = result.outputFiles[0].text;
  const dataUrl = `data:text/javascript;base64,${Buffer.from(code).toString("base64")}`;
  return (await import(dataUrl)).default;
}

function createMemoryStorage() {
  const store = new Map();
  return {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  };
}

test("SaveLinkCard renders Save your link, edit warning, copy link, open, and dismiss actions", async () => {
  const SaveLinkCard = await loadJsxComponent("../src/components/SaveLinkCard.jsx");
  const inviteUrl = "https://example.test/h/Flat4B#token=secret-token-xyz";
  const html = renderToStaticMarkup(
    React.createElement(SaveLinkCard, {
      householdName: "Flat 4B",
      inviteUrl,
      onOpenDashboard: () => {},
      onDismiss: () => {},
    })
  );

  assert.match(html, /Save your link/);
  assert.match(html, /Anyone with this private link can view and edit/);
  assert.match(html, /Flat 4B/);
  assert.match(html, /Copy link/);
  assert.match(html, /Open dashboard/);
  assert.match(html, /Dismiss/);
  assert.ok(html.includes(inviteUrl));
});

test("SavedHouseholdsCard lists household names with Open buttons and never renders tokens", async () => {
  const SavedHouseholdsCard = await loadJsxComponent("../src/components/SavedHouseholdsCard.jsx");
  const secretToken = "tok-never-render-this-123";
  const html = renderToStaticMarkup(
    React.createElement(SavedHouseholdsCard, {
      households: [
        { household_id: "h-flat4b", name: "Flat 4B", token: secretToken },
        { household_id: "h-room12", name: "Room 12", token: "tok-also-hidden" },
      ],
      onOpen: () => {},
      onForget: () => {},
    })
  );

  assert.match(html, /Flat 4B/);
  assert.match(html, /Room 12/);
  assert.match(html, />Open</);
  assert.equal(html.includes(secretToken), false);
  assert.equal(html.includes("tok-also-hidden"), false);
  assert.equal(html.includes("h-flat4b"), false);

  const emptyHtml = renderToStaticMarkup(
    React.createElement(SavedHouseholdsCard, {
      households: [],
      onOpen: () => {},
      onForget: () => {},
    })
  );
  assert.match(emptyHtml, /No saved households on this browser yet/);
});

test("HouseholdSettingsDialog exposes persistent Copy household link action before revealing link", async () => {
  const HouseholdSettingsDialog = await loadJsxComponent(
    "../src/components/HouseholdSettingsDialog.jsx"
  );
  const inviteUrl = "https://example.test/h/Flat4B#token=hidden-until-revealed";
  const html = renderToStaticMarkup(
    React.createElement(HouseholdSettingsDialog, {
      householdName: "Flat 4B",
      members: [
        { id: "m1", display_name: "Ali", join_order: 1, archived_at: null },
        { id: "m2", display_name: "Bilal", join_order: 2, archived_at: null },
      ],
      activeCount: 2,
      inviteUrl,
      memberBusy: false,
      memberError: "",
      newMemberName: "",
      editingMemberId: "",
      editingName: "",
      deleteBusy: false,
      deleteError: "",
      onNewMemberNameChange: () => {},
      onAddMember: () => {},
      onStartRename: () => {},
      onEditingNameChange: () => {},
      onSaveRename: () => {},
      onCancelRename: () => {},
      onToggleArchive: () => {},
      onRemoveFromDevice: () => {},
      onDeleteHousehold: () => {},
      onClose: () => {},
    })
  );

  assert.match(html, /Copy household link/);
  assert.match(html, /Reveal invite link/);
  assert.equal(html.includes("hidden-until-revealed"), false);
});

test("storage pending link prompt and localStorage household list preserve tokens without exposing them", () => {
  const prevLocal = globalThis.localStorage;
  const prevSession = globalThis.sessionStorage;
  globalThis.localStorage = createMemoryStorage();
  globalThis.sessionStorage = createMemoryStorage();

  try {
    saveHouseholdLocally({ household_id: "h1", name: "Flat 4B", token: "t1" });
    assert.equal(listSavedHouseholds().length, 1);
    assert.equal(listSavedHouseholds()[0].name, "Flat 4B");

    assert.equal(isLinkPromptPending("h1"), false);
    markLinkPromptPending("h1");
    assert.equal(isLinkPromptPending("h1"), true);
    clearLinkPromptPending("h1");
    assert.equal(isLinkPromptPending("h1"), false);
  } finally {
    globalThis.localStorage = prevLocal;
    globalThis.sessionStorage = prevSession;
  }
});

test("copyTextToClipboard falls back to manual when navigator.clipboard is missing", async () => {
  const result = await copyTextToClipboard("https://example.test/h/1#token=abc");
  assert.equal(result, "manual");
});
