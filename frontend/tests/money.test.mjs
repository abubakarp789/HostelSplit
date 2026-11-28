import assert from "node:assert/strict";
import test from "node:test";
import { formatPkr, parseAmountToPaisa, repaymentWarning, splitEqual } from "../src/utils/money.js";

const MEMBERS = [
  { id: "m1", display_name: "Ali", join_order: 1 },
  { id: "m2", display_name: "Bilal", join_order: 2 },
  { id: "m3", display_name: "Hina", join_order: 3 },
];

test("PKR 100 among 3 splits into 33.34, 33.33, 33.33 by join_order", () => {
  const amount = parseAmountToPaisa("100");
  assert.equal(amount, 10_000);
  const shares = splitEqual(amount, ["m3", "m1", "m2"], MEMBERS);
  assert.deepEqual(
    shares.map((s) => formatPkr(s.share_paisa)),
    ["PKR 33.34", "PKR 33.33", "PKR 33.33"]
  );
  assert.equal(
    shares.reduce((acc, s) => acc + s.share_paisa, 0),
    10_000
  );
});

test("PKR 0.01 among 3 splits into 0.01, 0, 0", () => {
  const amount = parseAmountToPaisa("0.01");
  assert.equal(amount, 1);
  const shares = splitEqual(amount, ["m1", "m2", "m3"], MEMBERS);
  assert.deepEqual(
    shares.map((s) => formatPkr(s.share_paisa)),
    ["PKR 0.01", "PKR 0", "PKR 0"]
  );
});

test("PKR 3,000 among 3 splits into PKR 1,000 each", () => {
  const amount = parseAmountToPaisa("3000");
  assert.equal(amount, 300_000);
  const shares = splitEqual(amount, ["m1", "m2", "m3"], MEMBERS);
  assert.deepEqual(
    shares.map((s) => formatPkr(s.share_paisa)),
    ["PKR 1,000", "PKR 1,000", "PKR 1,000"]
  );
});

test("rejects 100.001 and invalid decimal formats", () => {
  for (const bad of ["100.001", "0", "0.00", "-10", "1e4", "1,000", "NaN", "1000000.01", ""]) {
    assert.throws(() => parseAmountToPaisa(bad), `Expected rejection for "${bad}"`);
  }
});

test("repaymentWarning flags overpayment and reverse direction cleanly", () => {
  const balances = { m1: 140_000, m2: -40_000, m3: -100_000 };
  assert.deepEqual(repaymentWarning("m3", "m1", 50_000, balances), []);
  const over = repaymentWarning("m3", "m1", 150_000, balances);
  assert.equal(over.length, 2);
  const reverse = repaymentWarning("m1", "m3", 10_000, balances);
  assert.equal(reverse.length, 2);
});
