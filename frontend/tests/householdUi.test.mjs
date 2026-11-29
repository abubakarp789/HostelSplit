import assert from "node:assert/strict";
import test from "node:test";
import {
  applyDialogMutationError,
  getAddExpenseAvailability,
  isUnavailableError,
} from "../src/utils/householdUi.js";

test("getAddExpenseAvailability disables and explains when every member is archived", () => {
  const allArchived = [
    { id: "m1", display_name: "Ali", archived_at: "2026-11-29T00:00:00Z" },
    { id: "m2", display_name: "Bilal", archived_at: "2026-11-29T00:00:00Z" },
  ];
  assert.deepEqual(getAddExpenseAvailability(allArchived), {
    activeCount: 0,
    disabled: true,
    reason: "Add or restore a member to record expenses.",
  });

  const oneActive = [
    ...allArchived,
    { id: "m3", display_name: "Hina", archived_at: null },
  ];
  assert.deepEqual(getAddExpenseAvailability(oneActive), {
    activeCount: 1,
    disabled: false,
    reason: "",
  });
});

test("applyDialogMutationError transitions to unavailable on 404 without inline error", () => {
  const err404 = Object.assign(new Error("Household unavailable."), { status: 404 });
  assert.equal(isUnavailableError(err404), true);

  let unavailableCalls = 0;
  let inlineMessage = "";
  const outcome404 = applyDialogMutationError(
    err404,
    () => {
      unavailableCalls += 1;
    },
    (err) => {
      inlineMessage = err.message;
    }
  );
  assert.equal(outcome404, "unavailable");
  assert.equal(unavailableCalls, 1);
  assert.equal(inlineMessage, "");

  const err422 = Object.assign(new Error("Amount too large."), { status: 422 });
  assert.equal(isUnavailableError(err422), false);
  const outcome422 = applyDialogMutationError(
    err422,
    () => {
      unavailableCalls += 1;
    },
    (err) => {
      inlineMessage = err.message;
    }
  );
  assert.equal(outcome422, "inline_error");
  assert.equal(unavailableCalls, 1);
  assert.equal(inlineMessage, "Amount too large.");
});
