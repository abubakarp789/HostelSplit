import assert from "node:assert/strict";
import test from "node:test";
import { parseRoute } from "../src/utils/routes.js";

test("parseRoute matches landing, household, and unknown not_found paths", () => {
  assert.deepEqual(parseRoute("/"), { name: "landing" });
  assert.deepEqual(parseRoute(""), { name: "landing" });
  assert.deepEqual(parseRoute("/h/Flat4B_123"), { name: "household", householdId: "Flat4B_123" });
  assert.deepEqual(parseRoute("/h/Flat4B_123/"), { name: "household", householdId: "Flat4B_123" });
  assert.deepEqual(parseRoute("/foo"), { name: "not_found", pathname: "/foo" });
  assert.deepEqual(parseRoute("/h/"), { name: "not_found", pathname: "/h/" });
  assert.deepEqual(parseRoute("/h/Flat4B/extra"), {
    name: "not_found",
    pathname: "/h/Flat4B/extra",
  });
});
