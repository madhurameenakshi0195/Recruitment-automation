const $ = id => document.getElementById(id);
const candSel = $("candidate-select"), jobSel = $("job-select"), body = $("resume-body");

async function api(url, opts) {
    const r = await fetch(url, opts);
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || "Request failed");
    return data;
}

function option(sel, value, text) {
    const o = document.createElement("option");
    o.value = value; o.textContent = text; sel.appendChild(o);
}

async function init() {
    const [cands, jobs] = await Promise.all([api("/api/candidates/"), api("/api/jobs/")]);
    cands.filter(c => c.is_active).forEach(c => option(candSel, c.id, c.full_name));
    jobs.filter(j => j.is_relevant).forEach(j => option(jobSel, j.id, `${j.job_title} — ${j.company_name || "n/a"}`));
    await loadResumes();
}

function cell(row, content) {
    const td = document.createElement("td");
    if (content instanceof Node) td.appendChild(content); else td.textContent = content;
    row.appendChild(td); return td;
}

function button(label, fn) {
    const b = document.createElement("button");
    b.className = "secondary-button"; b.textContent = label; b.addEventListener("click", fn); return b;
}

async function loadResumes() {
    body.replaceChildren();
    if (!candSel.value) return;
    const rows = await api(`/api/candidates/${candSel.value}/resumes`);
    if (!rows.length) { const tr = document.createElement("tr"); cell(tr, "No resumes yet").colSpan = 5; body.appendChild(tr); return; }
    rows.forEach(r => {
        const tr = document.createElement("tr");
        cell(tr, r.original_filename);
        cell(tr, r.resume_type === "customized" ? `tailored (job ${r.job_opportunity_id})` : "original");
        cell(tr, r.is_primary ? "Yes" : "");
        cell(tr, new Date(r.uploaded_at).toLocaleString());
        const actions = document.createElement("div");
        const dl = document.createElement("a"); dl.href = `/api/resumes/${r.id}/download`; dl.textContent = "Download "; actions.appendChild(dl);
        if (r.has_pdf) { const p = document.createElement("a"); p.href = `/api/resumes/${r.id}/download?format=pdf`; p.textContent = "PDF "; actions.appendChild(p); }
        if (r.resume_type === "original" && !r.is_primary)
            actions.appendChild(button("Make primary", async () => { await api(`/api/resumes/${r.id}/primary`, {method: "POST"}); loadResumes(); }));
        if (r.resume_type === "customized")
            actions.appendChild(button("Changes", async () => { $("report").textContent = JSON.stringify(await api(`/api/resumes/${r.id}/report`), null, 2); }));
        actions.appendChild(button("Delete", async () => {
            if (!confirm("Delete this resume?")) return;
            try { await api(`/api/resumes/${r.id}`, {method: "DELETE"}); loadResumes(); } catch (e) { alert(e.message); }
        }));
        cell(tr, actions); body.appendChild(tr);
    });
}

$("upload-btn").addEventListener("click", async () => {
    const f = $("resume-file").files[0];
    if (!f) { $("upload-msg").textContent = "Choose a file first"; return; }
    const fd = new FormData(); fd.append("resume", f);
    $("upload-msg").textContent = "Uploading...";
    try { await api(`/api/candidates/${candSel.value}/resumes`, {method: "POST", body: fd});
          $("upload-msg").textContent = "Uploaded"; $("resume-file").value = ""; loadResumes();
    } catch (e) { $("upload-msg").textContent = e.message; }
});

$("customize-btn").addEventListener("click", async () => {
    $("customize-msg").textContent = "Gemini is tailoring the resume (up to a minute)...";
    try {
        const res = await api("/api/resumes/customize", {method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({candidate_id: Number(candSel.value), job_id: Number(jobSel.value)})});
        $("customize-msg").textContent = "Created. Review the changes below before using it.";
        $("report").textContent = JSON.stringify(res.report, null, 2); loadResumes();
    } catch (e) { $("customize-msg").textContent = e.message; }
});

candSel.addEventListener("change", loadResumes);
$("refresh").addEventListener("click", loadResumes);
init().catch(e => { $("upload-msg").textContent = e.message; });
