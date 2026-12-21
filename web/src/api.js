async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

export const api = {
  state: () => request("/api/state"),
  rerun: () => request("/api/run", { method: "POST" }),
  policies: () => request("/api/policies"),
  savePolicies: (policies) => request("/api/policies", { method: "PUT", body: JSON.stringify(policies) }),
  review: (emailId, status, reply) =>
    request(`/api/reviews/${emailId}`, { method: "POST", body: JSON.stringify({ status, reply }) }),
};
