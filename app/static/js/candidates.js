
const API_URL = "/api/candidates/";

const form = document.getElementById("candidate-form");
const tableBody = document.getElementById("candidate-table-body");
const formMessage = document.getElementById("form-message");


// Fetch and display all candidates
async function loadCandidates() {

    tableBody.innerHTML = `
        <tr>
            <td colspan="6">Loading candidates...</td>
        </tr>
    `;

    try {

        const response = await fetch(API_URL);

        if (!response.ok) {
            throw new Error("Could not fetch candidates");
        }

        const candidates = await response.json();

        tableBody.replaceChildren();

        if (candidates.length === 0) {

            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 6;
            cell.textContent = "No candidates registered yet.";

            row.appendChild(cell);
            tableBody.appendChild(row);

            return;
        }

        candidates.forEach(candidate => {

            const row = document.createElement("tr");

            const values = [
                candidate.full_name,
                candidate.email,
                candidate.location || "Not provided",
                candidate.experience_years ?? "Not provided",
                candidate.skills || "Not provided"
            ];

            values.forEach(value => {

                const cell = document.createElement("td");

                // textContent prevents HTML injection
                cell.textContent = value;

                row.appendChild(cell);
            });

            // Gmail connection cell
            const gmailCell = document.createElement("td");

            if (candidate.gmail_connected) {
                gmailCell.textContent = candidate.gmail_email + " ✓";
            } else {
                const link = document.createElement("a");
                link.href = "/auth/google/connect/" + candidate.id;
                link.textContent = "Connect Gmail";
                gmailCell.appendChild(link);
            }

            row.appendChild(gmailCell);
            tableBody.appendChild(row);

        });

    } catch (error) {

        tableBody.innerHTML = `
            <tr>
                <td colspan="6">Unable to load candidates.</td>
            </tr>
        `;

        console.error(error);
    }
}


// Register a new candidate
form.addEventListener("submit", async function(event) {

    event.preventDefault();

    const candidateData = {

        full_name: document.getElementById("full_name").value.trim(),

        email: document.getElementById("email").value.trim(),

        phone: document.getElementById("phone").value.trim(),

        location: document.getElementById("location").value.trim(),

        experience_years:
            document.getElementById("experience_years").value === ""
                ? null
                : Number(document.getElementById("experience_years").value),

        skills: document.getElementById("skills").value.trim(),

        target_roles: document.getElementById("target_roles").value.trim(),

        professional_summary:
            document.getElementById("professional_summary").value.trim()

    };

    formMessage.textContent = "Saving candidate...";

    try {

        const response = await fetch(API_URL, {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(candidateData)

        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Could not save candidate");
        }

        formMessage.textContent = "Candidate registered successfully!";

        form.reset();

        await loadCandidates();

    } catch (error) {

        formMessage.textContent = error.message;

    }

});


// Refresh button
document.getElementById("refresh-candidates")
    .addEventListener("click", loadCandidates);


// Load candidates when page opens
loadCandidates();
