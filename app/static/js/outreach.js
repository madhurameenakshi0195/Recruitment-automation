const $ = id => document.getElementById(id);
let current = null;

async function api(url, opts) {
    const r = await fetch(url, opts);
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || "Request failed");
    return data;
}
const post = (url, body) => api(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});

function option(sel, v, t) { const o = document.createElement("option"); o.value = v; o.textContent = t; sel.appendChild(o); }

async function init() {
    const [cands, jobs] = await Promise.all([api("/api/candidates/"), api("/api/jobs/")]);
    cands.filter(c => c.is_active).forEach(c => option($("o-candidate"), c.id, c.full_name + (c.gmail_connected ? "" : " (Gmail not connected)")));
    jobs.filter(j => j.is_relevant).forEach(j => option($("o-job"), j.id, `${j.job_title} — ${j.company_name || "n/a"}`));
    loadCampaigns();
}

function cell(tr, content) { const td = document.createElement("td"); if (content instanceof Node) td.appendChild(content); else td.textContent = content ?? ""; tr.appendChild(td); }

async function loadCampaigns() {
    const rows = await api("/api/outreach/");
    const body = $("camp-body"); body.replaceChildren();
    rows.forEach(c => {
        const tr = document.createElement("tr");
        cell(tr, c.candidate_name); cell(tr, `${c.job_title} (${c.company_name || "n/a"})`); cell(tr, c.recruiter_email);
        cell(tr, c.status + (c.error_message ? ` — ${c.error_message}` : ""));
        cell(tr, c.sent_at ? new Date(c.sent_at).toLocaleString() : "");
        const b = document.createElement("button"); b.className = "secondary-button"; b.textContent = "Open";
        b.addEventListener("click", () => openPreview(c.id)); cell(tr, b);
        body.appendChild(tr);
    });
}

function render(c) {
    current = c; $("preview-panel").hidden = false;
    $("p-meta").textContent = `To: ${c.recruiter_name} <${c.recruiter_email}> · Status: ${c.status}`;
    $("p-subject").value = c.email_subject || ""; $("p-body").value = c.email_body || "";
    $("p-cc").value = c.cc || ""; $("p-bcc").value = c.bcc || "";
    $("p-attach").textContent = "Attachment: " + (c.resume_name || "none");
    const editable = c.status === "draft" || c.status === "approved";
    ["p-subject", "p-body", "p-cc", "p-bcc"].forEach(i => $(i).disabled = !editable);
    $("save-btn").hidden = !editable; $("approve-btn").hidden = c.status !== "draft";
    $("send-btn").hidden = c.status !== "approved";
    $("cancel-btn").hidden = ["sent", "sending", "cancelled"].includes(c.status);
}

async function openPreview(id) { render(await api(`/api/outreach/${id}`)); $("p-msg").textContent = ""; window.scrollTo(0, document.body.scrollHeight * 0.3); }

async function act(fn, ok) {
    $("p-msg").textContent = "Working...";
    try { const c = await fn(); render(c); $("p-msg").textContent = ok; loadCampaigns(); }
    catch (e) { $("p-msg").textContent = e.message; loadCampaigns(); }
}

$("create-btn").addEventListener("click", async () => {
    $("create-msg").textContent = "Generating draft...";
    try {
        const c = await post("/api/outreach/", {candidate_id: Number($("o-candidate").value), job_id: Number($("o-job").value),
            cc: $("o-cc").value, bcc: $("o-bcc").value});
        $("create-msg").textContent = "Draft created — review it below."; render(c); loadCampaigns();
    } catch (e) { $("create-msg").textContent = e.message; }
});
$("save-btn").addEventListener("click", () => act(() => api(`/api/outreach/${current.id}`, {method: "PUT", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({email_subject: $("p-subject").value, email_body: $("p-body").value, cc: $("p-cc").value, bcc: $("p-bcc").value})}), "Saved (re-approval required)"));
$("approve-btn").addEventListener("click", () => act(() => post(`/api/outreach/${current.id}/approve`), "Approved"));
$("send-btn").addEventListener("click", () => {
    if (!confirm(`Send this email to ${current.recruiter_email} now?`)) return;
    act(() => post(`/api/outreach/${current.id}/send`), "Sent!");
});
$("cancel-btn").addEventListener("click", () => act(() => post(`/api/outreach/${current.id}/cancel`), "Cancelled"));
$("refresh").addEventListener("click", loadCampaigns);
init().catch(e => { $("create-msg").textContent = e.message; });
