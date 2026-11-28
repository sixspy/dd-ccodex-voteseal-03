window.VSApi = (function () {
  let token = localStorage.getItem("voteseal_token") || "";

  async function req(path, opts = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    if (token) headers.Authorization = "Bearer " + token;
    const res = await fetch(path, Object.assign({}, opts, { headers }));
    let data = null;
    const text = await res.text();
    try { data = text ? JSON.parse(text) : null; } catch (e) { data = { detail: text }; }
    if (!res.ok) {
      const msg = (data && (data.detail || data.message)) || res.statusText;
      throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    }
    return data;
  }

  return {
    setToken(t) { token = t || ""; if (t) localStorage.setItem("voteseal_token", t); else localStorage.removeItem("voteseal_token"); },
    getToken() { return token; },
    login: (username, password) => req("/api/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
    me: () => req("/api/auth/me"),
    logout: () => req("/api/auth/logout", { method: "POST" }),
    health: () => req("/api/health"),
    dashboard: () => req("/api/dashboard"),
    councils: () => req("/api/councils"),
    createCouncil: (body) => req("/api/councils", { method: "POST", body: JSON.stringify(body) }),
    freezeCouncil: (id) => req(`/api/councils/${id}/freeze`, { method: "POST" }),
    activateCouncil: (id) => req(`/api/councils/${id}/activate`, { method: "POST" }),
    delegates: () => req("/api/power/delegates"),
    delegations: () => req("/api/power/delegations"),
    createDelegation: (body) => req("/api/power/delegations", { method: "POST", body: JSON.stringify(body) }),
    revokeDelegation: (code) => req(`/api/power/delegations/${code}/revoke`, { method: "POST" }),
    upsertDelegate: (body) => req("/api/power/delegates", { method: "POST", body: JSON.stringify(body) }),
    snapshots: () => req("/api/snapshots"),
    getSnapshot: (id) => req(`/api/snapshots/${id}`),
    createSnapshot: (body) => req("/api/snapshots", { method: "POST", body: JSON.stringify(body) }),
    freezeSnapshot: (id) => req(`/api/snapshots/${id}/freeze`, { method: "POST" }),
    voidSnapshot: (id) => req(`/api/snapshots/${id}/void`, { method: "POST" }),
    proposals: () => req("/api/proposals"),
    getProposal: (id) => req(`/api/proposals/${id}`),
    createProposal: (body) => req("/api/proposals", { method: "POST", body: JSON.stringify(body) }),
    publishProposal: (id, body) => req(`/api/proposals/${id}/publish`, { method: "POST", body: JSON.stringify(body) }),
    tallyProposal: (id) => req(`/api/proposals/${id}/tally`, { method: "POST" }),
    cancelProposal: (id) => req(`/api/proposals/${id}/cancel`, { method: "POST" }),
    ballots: (proposalId) => req(proposalId ? `/api/ballots?proposal_id=${proposalId}` : "/api/ballots"),
    castBallot: (body) => req("/api/ballots", { method: "POST", body: JSON.stringify(body) }),
    timelock: () => req("/api/timelock"),
    enqueue: (body) => req("/api/timelock/enqueue", { method: "POST", body: JSON.stringify(body) }),
    markReady: (id) => req(`/api/timelock/${id}/mark-ready`, { method: "POST" }),
    cancelQueue: (id) => req(`/api/timelock/${id}/cancel`, { method: "POST" }),
    receipts: () => req("/api/execute/receipts"),
    execute: (body) => req("/api/execute", { method: "POST", body: JSON.stringify(body) }),
    vetoes: () => req("/api/veto"),
    veto: (body) => req("/api/veto", { method: "POST", body: JSON.stringify(body) }),
    timeline: () => req("/api/history/timeline"),
    audit: () => req("/api/audit"),
    stubs: () => req("/api/stubs"),
    stubL1: () => req("/api/stubs/l1_rpc/call", { method: "POST", body: "{}" }),
    stubOracle: () => req("/api/stubs/snapshot_oracle/pull", { method: "POST", body: "{}" }),
    quorumPreview: (id) => req(`/api/quorum/preview/${id}`),
    quorumMatrix: (id) => req(`/api/quorum/council/${id}/matrix`),
    reportFunnel: () => req("/api/reports/funnel"),
    reportWaterline: () => req("/api/reports/timelock-waterline"),
    reportConcentration: () => req("/api/reports/power-concentration"),
    reportLatency: () => req("/api/reports/execution-latency"),
  };
})();
