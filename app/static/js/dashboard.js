Promise.all([fetch("/api/candidates/"), fetch("/api/jobs/"), fetch("/api/recruiters/"), fetch("/api/analytics/summary")])
  .then(rs => Promise.all(rs.map(r => r.json())))
  .then(([c, j, r, a]) => {
    document.getElementById("candidate-count").textContent = c.length;
    document.getElementById("job-count").textContent = j.length;
    document.getElementById("recruiter-count").textContent = r.length;
    document.getElementById("campaign-count").textContent = a.campaigns_total;
    document.querySelectorAll(".status-indicator")[0].textContent = "Online";
  }).catch(() => {});
