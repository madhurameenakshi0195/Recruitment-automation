
const jobForm = document.getElementById("jobForm");
const jobsTable = document.getElementById("jobsTable");
const jobMessage = document.getElementById("jobMessage");

async function loadJobs() {
    try {
        const response = await fetch("/api/jobs/");

        if (!response.ok) {
            throw new Error("Failed to fetch jobs");
        }

        const jobs = await response.json();
        jobsTable.replaceChildren();

        if (jobs.length === 0) {
            const row = jobsTable.insertRow();
            const cell = row.insertCell();
            cell.colSpan = 6;
            cell.textContent = "No job opportunities found.";
            return;
        }

        jobs.forEach(job => {
            const row = document.createElement("tr");

            const values = [
                job.job_title,
                job.company_name,
                job.location,
                job.employment_type,
                job.is_relevant ? "Relevant" : "Rejected",
                job.source_url || "Manual entry"
            ];

            values.forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = value ?? "—";
                row.appendChild(cell);
            });

            jobsTable.appendChild(row);
        });

    } catch (error) {
        console.error("Job loading error:", error);
        jobMessage.textContent = error.message;
    }
}

jobForm.addEventListener("submit", async event => {
    event.preventDefault();

    const formData = new FormData(jobForm);
    const job = Object.fromEntries(formData.entries());

    jobMessage.textContent = "Analyzing job...";

    try {
        const response = await fetch("/api/jobs/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(job)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Job submission failed");
        }

        jobMessage.textContent = result.is_relevant
            ? "Job saved and marked relevant."
            : `Job saved but rejected: ${result.rejection_reason}`;

        jobForm.reset();
        await loadJobs();

    } catch (error) {
        jobMessage.textContent = error.message;
    }
});

document.getElementById("refreshJobs")
    .addEventListener("click", loadJobs);

loadJobs();

