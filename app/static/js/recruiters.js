
const recruiterForm = document.getElementById("recruiterForm");
const recruitersTable = document.getElementById("recruitersTable");
const recruiterMessage = document.getElementById("recruiterMessage");
const recruiterSearch = document.getElementById("recruiterSearch");

let recruiters = [];

async function loadRecruiters() {
    try {
        const response = await fetch("/api/recruiters/");

        if (!response.ok) {
            throw new Error("Could not load recruiters");
        }

        recruiters = await response.json();
        renderRecruiters(recruiters);
    } catch (error) {
        recruitersTable.textContent = "";
        const row = recruitersTable.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 6;
        cell.textContent = error.message;
    }
}

function renderRecruiters(data) {
    recruitersTable.replaceChildren();

    if (data.length === 0) {
        const row = recruitersTable.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 6;
        cell.textContent = "No recruiters found.";
        return;
    }

    data.forEach(recruiter => {
        const row = recruitersTable.insertRow();

        [
            recruiter.full_name,
            recruiter.email,
            recruiter.company_name,
            recruiter.job_title,
            recruiter.location,
            recruiter.is_verified ? "Verified" : "Unverified"
        ].forEach(value => {
            const cell = row.insertCell();
            cell.textContent = value || "—";
        });
    });
}

recruiterForm.addEventListener("submit", async event => {
    event.preventDefault();

    const formData = new FormData(recruiterForm);
    const recruiter = Object.fromEntries(formData.entries());

    try {
        const response = await fetch("/api/recruiters/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(recruiter)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Failed to add recruiter");
        }

        recruiterMessage.textContent = "Recruiter added successfully!";
        recruiterForm.reset();
        await loadRecruiters();

    } catch (error) {
        recruiterMessage.textContent = error.message;
    }
});

recruiterSearch.addEventListener("input", () => {
    const query = recruiterSearch.value.toLowerCase();

    const filtered = recruiters.filter(recruiter =>
        [
            recruiter.full_name,
            recruiter.email,
            recruiter.company_name,
            recruiter.job_title,
            recruiter.location
        ].some(value =>
            (value || "").toLowerCase().includes(query)
        )
    );

    renderRecruiters(filtered);
});

document.getElementById("refreshRecruiters")
    .addEventListener("click", loadRecruiters);

loadRecruiters();

