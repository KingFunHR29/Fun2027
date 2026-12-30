
import os
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from services.api import (
    question_paper,
    submit_subjective_answer,
    request_api,
    headers,
)

UPLOAD_TYPE = "UPLOAD_SUBJECTIVE_ANSWER"
UPLOAD_FILE_TYPE = "NORMAL"
PDF_OUTPUT_DIR = Path("uploads/phase_two")
PDF_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class PhaseTwoError(Exception):
    """Raised when a Phase 2 operation fails."""


def _response_json(response: Any, action: str) -> dict:
    """Convert an existing API helper response to JSON safely."""
    if isinstance(response, dict):
        return response

    try:
        data = response.json()
    except Exception as exc:
        raise PhaseTwoError(
            f"{action}: API returned a non-JSON response "
            f"(HTTP {getattr(response, 'status_code', 'unknown')})."
        ) from exc

    if not getattr(response, "ok", True):
        raise PhaseTwoError(
            f"{action}: HTTP {response.status_code}: "
            f"{data.get('message', response.text)}"
        )

    return data


def stage_1_fetch_questions(
    token: str,
    user_id: str,
    question_paper_id: str,
    session_id:str
) -> list[dict]:

    """
    Stage 1: Fetch question paper and extract subjective questions.
    """

    questions = []

    # 1. Fetch question paper
    paper = question_paper(
        token,
        user_id,
        question_paper_id
    )

    if not isinstance(paper, dict):

        paper = _response_json(
            paper,
            "Fetch question paper"
        )

    # 2. Extract question list
    paper_data = paper.get("data", {})

    question_list = paper_data.get("data", [])

    # 3. Filter subjective questions
    for q in question_list:

        if str(q.get("type", "")).upper() == "SUBJECTIVE":

            questions.append({

                "id": q.get("id"),

                "question": q.get("question"),

                "type": q.get("type")

            })

    # 4. Validate questions
    if not questions:

        raise PhaseTwoError(
            "No subjective questions found in question paper."
        )

    # 5. Log result
    print(
        f"Found {len(questions)} subjective questions"
    )

    return questions

def stage_2_validate_answer_key(
    questions: list[dict],
    answer_key: dict,
) -> tuple[dict, dict]:
    """
    Stage 2: Categorize by the question-paper TYPE field.
    The answer key is shared across students for the same paper.
    """
    if not isinstance(answer_key, dict):
        raise PhaseTwoError("answer_key must be a JSON object.")

    objective_answers = {}
    subjective_answers = {}
    question_ids = set()

    for question in questions:
        qid = str(question.get("id", "")).strip()
        qtype = str(question.get("type", "")).strip().upper()

        if not qid:
            raise PhaseTwoError("A question from the API has no ID.")

        question_ids.add(qid)

        if qid not in answer_key:
            raise PhaseTwoError(f"Answer key is missing question ID {qid}.")

        answer = answer_key[qid]

        if qtype == "OBJECTIVE":
            try:
                option = int(answer)
            except (TypeError, ValueError):
                raise PhaseTwoError(
                    f"Objective answer for question {qid} must be 1, 2, 3, or 4."
                )

            if option not in (1, 2, 3, 4):
                raise PhaseTwoError(
                    f"Objective answer for question {qid} must be 1, 2, 3, or 4."
                )

            objective_answers[qid] = option

        elif qtype == "SUBJECTIVE":
            if not isinstance(answer, str) or not answer.strip():
                raise PhaseTwoError(
                    f"Subjective answer for question {qid} must be non-empty text."
                )

            subjective_answers[qid] = answer.strip()

        else:
            raise PhaseTwoError(
                f"Unsupported question type {qtype!r} for question {qid}."
            )

    extra_ids = set(map(str, answer_key.keys())) - question_ids
    if extra_ids:
        raise PhaseTwoError(
            "Answer key contains question IDs not present in this paper: "
            + ", ".join(sorted(extra_ids))
        )

    return objective_answers, subjective_answers


def stage_3_submit_objective_answers(
    token: str,
    user_id: str,
    schedule_exam_id: str,
    objective_answers: dict,
) -> list[dict]:
    """
    Stage 3: Use the existing request_api() and headers() helpers.
    Endpoint and payload follow the captured exam submission request.
    """
    results = []

    for qid, option in objective_answers.items():
        payload = {
            "objective_answer": int(option),
            "schedule_exam_id": schedule_exam_id,
            "question_id": int(qid),
        }

        response = request_api(
            "POST",
            "/student/exam-answer-objective",
            headers=headers(token, user_id),
            json=payload,
        )
        data = _response_json(response, f"Submit objective question {qid}")

        if data.get("status") != "success":
            raise PhaseTwoError(
                f"Objective question {qid} was not accepted: "
                f"{data.get('message', 'Unknown API response')}"
            )

        results.append({
            "question_id": qid,
            "status": "success",
            "response": data,
        })

    return results


def stage_4_generate_subjective_pdf(
    question_id: str,
    answer_text: str,
    student_reference: str,
) -> str:
    """
    Stage 4A: Create a separate PDF for this student's answer to this question.
    Layout is intentionally simple pending confirmation of the required format.
    """
    safe_ref = "".join(
        char for char in str(student_reference)
        if char.isalnum() or char in ("-", "_")
    ) or "student"

    file_path = PDF_OUTPUT_DIR / f"{safe_ref}_Q{question_id}.pdf"

    pdf = canvas.Canvas(str(file_path), pagesize=A4)
    width, height = A4
    left = 55
    y = height - 60

    pdf.setTitle(f"Subjective Answer - Question {question_id}")
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(left, y, f"Subjective Answer - Question {question_id}")
    y -= 35

    pdf.setFont("Helvetica", 11)
    max_chars = 95

    for paragraph in answer_text.splitlines() or [""]:
        words = paragraph.split()
        line = ""

        for word in words:
            candidate = f"{line} {word}".strip()
            if len(candidate) > max_chars and line:
                if y < 60:
                    pdf.showPage()
                    pdf.setFont("Helvetica", 11)
                    y = height - 60
                pdf.drawString(left, y, line)
                y -= 17
                line = word
            else:
                line = candidate

        if y < 60:
            pdf.showPage()
            pdf.setFont("Helvetica", 11)
            y = height - 60

        pdf.drawString(left, y, line)
        y -= 20

    pdf.save()
    return str(file_path)


def stage_4_upload_subjective_pdf(
    token: str,
    user_id: str,
    pdf_path: str,
) -> str:
    """
    Stage 4B: Reuse request_api() for the existing file-upload endpoint.
    Returns data.url from the upload response.
    """
    upload_headers = headers(token, user_id).copy()
    # requests must create the multipart boundary itself.
    upload_headers.pop("content-type", None)

    with open(pdf_path, "rb") as pdf_file:
        response = request_api(
            "POST",
            "/student/file-upload",
            headers=upload_headers,
            data={
                "type": UPLOAD_TYPE,
                "fileType": UPLOAD_FILE_TYPE,
            },
            files={
                "file": (
                    os.path.basename(pdf_path),
                    pdf_file,
                    "application/pdf",
                )
            },
        )

    data = _response_json(response, "Upload subjective PDF")
    uploaded_url = data.get("data", {}).get("url")

    if data.get("status") != "success" or not uploaded_url:
        raise PhaseTwoError(
            f"Subjective PDF upload failed: "
            f"{data.get('message', 'Upload URL missing from response')}"
        )

    return uploaded_url


def stage_5_submit_subjective_answers(
    token: str,
    user_id: str,
    schedule_exam_id: str,
    subjective_answers: dict,
    student_reference: str,
) -> list[dict]:
    """
    Stage 5: Generate/upload one PDF per subjective question, then reuse
    submit_subjective_answer() from services/api.py.
    """
    results = []

    for qid, answer_text in subjective_answers.items():
        pdf_path = stage_4_generate_subjective_pdf(
            question_id=qid,
            answer_text=answer_text,
            student_reference=student_reference,
        )

        uploaded_url = stage_4_upload_subjective_pdf(
            token=token,
            user_id=user_id,
            pdf_path=pdf_path,
        )

        # Existing helper signature:
        # submit_subjective_answer(token, user_id, pdf_url,
        #                          schedule_exam_id, question_id)
        response = submit_subjective_answer(
            token,
            user_id,
            uploaded_url,
            schedule_exam_id,
            int(qid),
        )

        data = _response_json(response, f"Submit subjective question {qid}")

        if data.get("status") != "success":
            raise PhaseTwoError(
                f"Subjective question {qid} was not accepted: "
                f"{data.get('message', 'Unknown API response')}"
            )

        results.append({
            "question_id": qid,
            "pdf_url": uploaded_url,
            "status": "success",
            "response": data,
        })

    return results


def run_phase_two(
    token: str,
    user_id: str,
    schedule_exam_id: str,
    question_paper_id: str,
    answer_key: dict,
    student_reference: str,
) -> dict:
    """
    Run Phase 2 only.
    Does not create an exam session and does not finish the exam.
    """
    questions = stage_1_fetch_questions(
        token=token,
        user_id=user_id,
        question_paper_id=question_paper_id,
    )

    objective_answers, subjective_answers = stage_2_validate_answer_key(
        questions=questions,
        answer_key=answer_key,
    )

    objective_results = stage_3_submit_objective_answers(
        token=token,
        user_id=user_id,
        schedule_exam_id=schedule_exam_id,
        objective_answers=objective_answers,
    )

    subjective_results = stage_5_submit_subjective_answers(
        token=token,
        user_id=user_id,
        schedule_exam_id=schedule_exam_id,
        subjective_answers=subjective_answers,
        student_reference=student_reference,
    )

    return {
        "status": "success",
        "question_count": len(questions),
        "objective_count": len(objective_answers),
        "subjective_count": len(subjective_answers),
        "objective_results": objective_results,
        "subjective_results": subjective_results,
        "message": "Phase 2 answer submission completed.",
    }