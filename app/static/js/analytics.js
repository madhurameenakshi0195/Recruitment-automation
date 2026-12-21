const LABELS = [
    ["opportunities_discovered", "Opportunities discovered"], ["relevant_jobs", "Relevant jobs"],
    ["rejected_jobs", "Rejected jobs"], ["recruiters_contacted", "Recruiters contacted"],
    ["emails_sent", "Emails sent"], ["emails_failed", "Emails failed"], ["send_success_rate", "Send success rate"],
];
fetch("/api/analytics/summary").then(r => r.json()).then(s => {
    const grid = document.getElementById("stats");
    LABELS.forEach(([key, label]) => {
        const card = document.createElement("div"); card.className = "stat-card";
        const p = document.createElement("p"); p.textContent = label;
        const h = document.createElement("h2");
        h.textContent = key === "send_success_rate" ? (s[key] == null ? "n/a" : s[key] + "%") : s[key];
        card.append(p, h); grid.appendChild(card);
    });
    const entries = Object.entries(s.campaigns_by_status);
    document.getElementById("by-status").textContent = entries.length ? entries.map(([k, v]) => `${k}: ${v}`).join("  ·  ") : "No campaigns yet";
});
