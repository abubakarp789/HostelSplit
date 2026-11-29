function extractErrorMessage(body, status) {
  if (status === 429) {
    if (typeof body?.detail === "string" && body.detail.trim()) return body.detail;
    return "Too many requests right now. Please wait a minute and try again.";
  }
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail) && body.detail[0]?.msg) return body.detail[0].msg;
  return `Request failed (HTTP ${status})`;
}

async function apiRequest(path, { method = "GET", token = "", body } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const res = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (res.status === 204) {
    if (!res.ok) {
      throw new Error(`Request failed (HTTP ${res.status})`);
    }
    return null;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = new Error(extractErrorMessage(data, res.status));
    error.status = res.status;
    throw error;
  }
  return data;
}

export function checkHealth({ checkDb = true } = {}) {
  return apiRequest(`/api/health?check_db=${checkDb ? "true" : "false"}`);
}

export function createHousehold(name, memberNames) {
  return apiRequest("/api/households", {
    method: "POST",
    body: { name, member_names: memberNames },
  });
}

export function createSampleHousehold() {
  return apiRequest("/api/households/sample", {
    method: "POST",
  });
}

export function deleteHousehold(householdId, token) {
  return apiRequest(`/api/households/${encodeURIComponent(householdId)}`, {
    method: "DELETE",
    token,
  });
}

export function getHousehold(householdId, token) {
  return apiRequest(`/api/households/${encodeURIComponent(householdId)}`, { token });
}

export function addMember(householdId, token, displayName) {
  return apiRequest(`/api/households/${encodeURIComponent(householdId)}/members`, {
    method: "POST",
    token,
    body: { display_name: displayName },
  });
}

export function updateMember(householdId, token, memberId, patch) {
  return apiRequest(
    `/api/households/${encodeURIComponent(householdId)}/members/${encodeURIComponent(memberId)}`,
    {
      method: "PATCH",
      token,
      body: patch,
    }
  );
}

export function addExpense(householdId, token, payload) {
  return apiRequest(`/api/households/${encodeURIComponent(householdId)}/expenses`, {
    method: "POST",
    token,
    body: payload,
  });
}

export function updateExpense(householdId, token, expenseId, payload) {
  return apiRequest(
    `/api/households/${encodeURIComponent(householdId)}/expenses/${encodeURIComponent(expenseId)}`,
    {
      method: "PATCH",
      token,
      body: payload,
    }
  );
}

export function deleteExpense(householdId, token, expenseId) {
  return apiRequest(
    `/api/households/${encodeURIComponent(householdId)}/expenses/${encodeURIComponent(expenseId)}`,
    {
      method: "DELETE",
      token,
    }
  );
}

export function recordRepayment(householdId, token, payload) {
  return apiRequest(`/api/households/${encodeURIComponent(householdId)}/repayments`, {
    method: "POST",
    token,
    body: payload,
  });
}

export function voidRepayment(householdId, token, repaymentId) {
  return apiRequest(
    `/api/households/${encodeURIComponent(householdId)}/repayments/${encodeURIComponent(repaymentId)}/void`,
    {
      method: "POST",
      token,
    }
  );
}
