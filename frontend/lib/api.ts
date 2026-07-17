const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem("token"); // in-memory-ish; avoid localStorage for tokens
}

export function setToken(token: string) {
  sessionStorage.setItem("token", token);
}

export function clearToken() {
  sessionStorage.removeItem("token");
}

async function request(path: string, options: RequestInit = {}) {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || "Request failed");
  }
  return res.json();
}

export const api = {
  register: (data: { full_name: string; email: string; password: string }) =>
    request("/auth/register", { method: "POST", body: JSON.stringify(data) }),

  login: (data: { email: string; password: string }) =>
    request("/auth/login", { method: "POST", body: JSON.stringify(data) }),

  myAccounts: () => request("/accounts/me"),

  history: (accountId: string) => request(`/transactions/history/${accountId}`),

  deposit: (data: { account_id: string; amount_cents: number }) =>
    request("/transactions/deposit", { method: "POST", body: JSON.stringify(data) }),

  withdraw: (data: { account_id: string; amount_cents: number }) =>
    request("/transactions/withdraw", { method: "POST", body: JSON.stringify(data) }),

  transfer: (data: { from_account_id: string; to_account_number: string; amount_cents: number }) =>
    request("/transactions/transfer", { method: "POST", body: JSON.stringify(data) }),

  flaggedQueue: () => request("/transactions/admin/flagged"),

  review: (txnId: string, approve: boolean) =>
    request(`/transactions/admin/review/${txnId}?approve=${approve}`, { method: "POST" }),
};
