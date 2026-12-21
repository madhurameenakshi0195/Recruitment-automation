
import os
import json
from pathlib import Path
import time

import pymupdf
from dotenv import load_dotenv
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from google import genai


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
)


# --------------------------------------------------
# 1. EXTRACT RESUME CONTENT
# --------------------------------------------------

def extract_resume_content(file_path):

    file_path = Path(file_path)
    paragraphs = []

    if not file_path.exists():
        raise FileNotFoundError(
            f"Resume not found: {file_path}"
        )

    extension = file_path.suffix.lower()

    # PDF extraction
    if extension == ".pdf":

        pdf = pymupdf.open(file_path)

        for page_number, page in enumerate(pdf):

            blocks = page.get_text("blocks")

            # Sort blocks in reading order
            blocks = sorted(
                blocks,
                key=lambda block: (block[1], block[0])
            )

            for block in blocks:

                text = block[4].strip()

                if not text:
                    continue

                # Join wrapped lines into one paragraph
                text = " ".join(text.split())

                paragraphs.append({
                    "index": len(paragraphs),
                    "text": text,
                    "page": page_number + 1
                })

        pdf.close()

    # DOCX extraction
    elif extension == ".docx":

        document = Document(file_path)

        for paragraph in document.paragraphs:

            text = paragraph.text.strip()

            if text:
                paragraphs.append({
                    "index": len(paragraphs),
                    "text": text
                })

    else:
        raise ValueError(
            "Only PDF and DOCX files are supported."
        )

    if not paragraphs:
        raise ValueError(
            "No readable text found in the resume."
        )

    return paragraphs


# --------------------------------------------------
# 2. EXTRACT JOB DESCRIPTION KEYWORDS
# --------------------------------------------------

def extract_jd_keywords(job_description):

    keywords = [
        "Java",
        "Spring Boot",
        "Spring Framework",
        "Microservices",
        "REST APIs",
        "Hibernate",
        "JPA",
        "SQL",
        "PostgreSQL",
        "MySQL",
        "Docker",
        "AWS",
        "Kafka",
        "Redis",
        "Git",
        "JUnit",
        "Mockito"
    ]

    jd_lower = job_description.lower()

    return [
        keyword
        for keyword in keywords
        if keyword.lower() in jd_lower
    ]


# --------------------------------------------------
# 3. GENERATE CUSTOMIZED CONTENT USING GEMINI
# --------------------------------------------------


def generate_customized_content(
    resume_content,
    job_description
):

    if not API_KEY:
        raise ValueError(
            "GEMINI_API_KEY is missing from .env"
        )

    client = genai.Client(
        api_key=API_KEY
    )

    prompt = f"""
You are an expert technical resume editor.

Customize the candidate's resume for the given job description.

STRICT RULES:

1. Never invent skills, technologies, experience or achievements.
2. Only use facts present in the original resume.
3. Never change company names, dates, degrees or qualifications.
4. Do not add technologies simply because they appear in the job description.
5. Preserve measurable achievements exactly.
6. Do not invent performance metrics.
7. Preserve the meaning of every project.
8. Do not rewrite contact information or headings.
9. Keep wording professional, concise and ATS-friendly.
10. Only rewrite paragraphs that genuinely benefit from customization.
11. Every returned index must refer to the original paragraph list.
12. Return an empty list if no changes are necessary.

JOB DESCRIPTION:

{job_description}

ORIGINAL RESUME PARAGRAPHS:

{json.dumps(resume_content, indent=2)}

Return valid JSON in this structure:

{{
    "rewritten_paragraphs": [
        {{
            "index": 0,
            "text": "Improved paragraph"
        }}
    ]
}}

Return JSON only.
"""

    # Retry temporary Gemini server failures.
    retry_delays = [3, 7, 12]

    for attempt in range(4):

        try:

            print(
                f"Gemini API request: attempt {attempt + 1}/4"
            )

            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json"
                }
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty response."
                )

            result = json.loads(response.text)

            if not isinstance(
                result.get("rewritten_paragraphs"), list
            ):
                raise ValueError(
                    "Invalid Gemini response structure."
                )

            return result

        except Exception as error:

            error_message = str(error).upper()

            temporary_error = any(
                marker in error_message
                for marker in [
                    "503",
                    "UNAVAILABLE",
                    "429",
                    "RESOURCE_EXHAUSTED",
                    "500",
                    "INTERNAL"
                ]
            )

            if not temporary_error:
                raise

            if attempt == 3:
                raise RuntimeError(
                    "Gemini is temporarily unavailable "
                    "after 4 attempts. Please try again later."
                ) from error

            delay = retry_delays[attempt]

            print(
                f"Temporary Gemini error. Retrying in {delay} seconds..."
            )

            time.sleep(delay)

    raise RuntimeError("Gemini request failed.")


# --------------------------------------------------
# 4. VALIDATE AI CHANGES
# --------------------------------------------------

def validate_rewrites(
    original_paragraphs,
    ai_result
):

    validated = {}

    for item in ai_result.get(
        "rewritten_paragraphs", []
    ):

        if not isinstance(item, dict):
            continue

        index = item.get("index")
        new_text = item.get("text")

        if not isinstance(index, int):
            continue

        if index < 0 or index >= len(
            original_paragraphs
        ):
            continue

        if not isinstance(new_text, str):
            continue

        new_text = new_text.strip()

        if not new_text:
            continue

        original_text = original_paragraphs[index]["text"]

        if new_text != original_text:
            validated[index] = new_text

    return validated


# --------------------------------------------------
# 5. GENERATE NEW DOCX RESUME
# --------------------------------------------------

def generate_docx(
    original_paragraphs,
    rewrites,
    output_path
):

    document = Document()

    # Page layout
    section = document.sections[0]

    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.65)
    section.right_margin = Inches(0.65)

    # Default font
    styles = document.styles

    styles["Normal"].font.name = "Arial"
    styles["Normal"].font.size = Pt(9)

    section_headings = {
        "EDUCATION",
        "PROJECTS",
        "EXPERIENCE",
        "INTERNSHIPS",
        "SKILLS",
        "CERTIFICATIONS",
        "ACHIEVEMENTS"
    }

    for paragraph_data in original_paragraphs:

        index = paragraph_data["index"]

        original_text = paragraph_data["text"]

        final_text = rewrites.get(
            index,
            original_text
        )

        paragraph = document.add_paragraph()

        paragraph.paragraph_format.space_after = Pt(3)

        # Detect section headings
        if original_text.upper().strip() in section_headings:

            paragraph.style = document.styles["Heading 2"]
            paragraph.add_run(final_text)

        else:

            run = paragraph.add_run(final_text)
            run.font.name = "Arial"
            run.font.size = Pt(9)

            # First paragraph is usually candidate name
            if index == 0:
                run.bold = True
                run.font.size = Pt(16)
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    document.save(output_path)

    return output_path


# --------------------------------------------------
# 6. MAIN CUSTOMIZATION FUNCTION
# --------------------------------------------------

def customize_resume(
    resume_path,
    job_description,
    output_path
):

    resume_path = Path(resume_path)

    output_path = Path(output_path)

    if not resume_path.exists():
        raise FileNotFoundError(
            f"Resume not found: {resume_path}"
        )

    if resume_path.resolve() == output_path.resolve():
        raise ValueError(
            "Output must not overwrite the original resume."
        )

    print("\n[1/4] Extracting resume content...")

    resume_content = extract_resume_content(
        resume_path
    )

    print(
        f"Extracted {len(resume_content)} content blocks."
    )

    print("\n[2/4] Analyzing job description...")

    keywords = extract_jd_keywords(
        job_description
    )

    print("Relevant keywords:", keywords)

    print("\n[3/4] Customizing resume with Gemini...")

    ai_result = generate_customized_content(
        resume_content,
        job_description
    )

    rewrites = validate_rewrites(
        resume_content,
        ai_result
    )

    print(
        f"Validated {len(rewrites)} rewritten paragraphs."
    )

    print("\n[4/4] Generating customized DOCX...")

    final_path = generate_docx(
        resume_content,
        rewrites,
        output_path
    )

    return {
        "output_path": str(final_path),
        "total_paragraphs": len(resume_content),
        "rewritten_count": len(rewrites),
        "keywords": keywords
    }


# --------------------------------------------------
# 7. TEST EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    resume = "clients/demo_candidate_resume.pdf"

    job_description = """
    Java Backend Developer

    Requirements:

    Java, Spring Boot, REST APIs, Microservices,
    PostgreSQL, Hibernate, Docker.

    Responsibilities:

    Build scalable backend applications.
    Design REST APIs.
    Work with relational databases.
    Develop reliable software systems.
    """

    output = "scratch/customized_resume.docx"

    try:

        result = customize_resume(
            resume,
            job_description,
            output
        )

        print("\nCUSTOMIZATION SUCCESSFUL")
        print("------------------------")

        for key, value in result.items():
            print(f"{key}: {value}")

    except Exception as error:

        print("\nCUSTOMIZATION FAILED")
        print("--------------------")
        print(type(error).__name__, ":", error)
