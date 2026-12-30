
import os
import json
import time
import requests
import pandas as pd
import concurrent.futures

from fastapi import (
    FastAPI,
    Request,
    UploadFile,
    File,
    Form
)
import base64

import json

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse


from services.phaseTwo import (
    stage_1_fetch_questions,
    run_phase_two,
    PhaseTwoError
)

from fastapi.responses import (
    HTMLResponse,
    RedirectResponse,
    StreamingResponse,
    JSONResponse,
    FileResponse
)

from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from sqlalchemy.orm import Session
from sqlalchemy import func

# Database
from database import SessionLocal, engine

# Models
from models import Base, StudentExam

# Common services
from services.services import (
    login_student,
    fetch_exam_schedule,
    parse_exam,
    fetch_student_profile
)

# Existing backend API services
from services.api import *
from services.phaseOne import run_phase_one
import uuid
from services.handwritten_notes import *


# ==================================================
# CREATE TABLES
# ==================================================

Base.metadata.create_all(bind=engine)


# ==================================================
# FASTAPI APP
# ==================================================

app = FastAPI(
    title="Student Exam Dashboard"
)


# ==================================================
# TEMPLATE FOLDER
# ==================================================

templates = Jinja2Templates(
    directory="templates"
)


# ==================================================
# UPLOAD FOLDER
# ==================================================

UPLOAD_FOLDER = "uploads"

os.makedirs(
    UPLOAD_FOLDER,
    exist_ok=True
)


# ==================================================
# DATABASE SESSION
# ==================================================

def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# ==================================================
# HOME PAGE
# ==================================================

@app.get("/debug")
def debug():
    return {
        "cwd": os.getcwd(),
        "files": os.listdir(".")
    }





@app.get("/", response_class=HTMLResponse)
async def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )

# ==================================================
# UPLOAD EXCEL
# ==================================================

@app.post("/upload")
async def upload_excel(
    file: UploadFile = File(...)
):

    file_path = os.path.join(
        UPLOAD_FOLDER,
        file.filename
    )

    with open(
        file_path,
        "wb"
    ) as buffer:

        buffer.write(
            await file.read()
        )

    df = pd.read_excel(
        file_path
    )

    db = SessionLocal()

    try:

        total_rows = len(df)

        processed = 0

        for _, row in df.iterrows():

            username = row.get(
                "username"
            )

            password = row.get(
                "password"
            )

            if pd.isna(username):
                continue

            if pd.isna(password):
                continue

            username = str(
                username
            ).strip()

            password = str(
                password
            ).strip()

            print(
                f"Processing -> {username}"
            )

            login_result, login_api = (
                login_student(
                    username,
                    password
                )
            )

            if (
                login_result.get(
                    "status"
                )
                != "success"
            ):

                print(
                    f"Login Failed -> {username}"
                )

                continue

            student = login_result[
                "data"
            ]
            print(student)

            token = student.get(
                "token"
            )

            student_id = student.get(
                "id"
            )
            reference_photo_url,api_name,session_id = fetch_student_profile(
                token,
                student_id
            )
            

            print("Reference photo found:", reference_photo_url)

            exams, exam_api = (
                fetch_exam_schedule(
                    token,
                    student_id
                )
            )

            if not exams:

                record = StudentExam(

                    name=student.get(
                        "name"
                    ),

                    username=username,

                    contact=student.get(
                        "contact"
                    ),

                    bearer_token=token,

                    student_id=str(
                        student_id
                    ),

                    exam_id="",

                    question_id="",

                    subject="NO EXAM DATA",

                    exam_date="",

                    start_time="",

                    end_time="",

                    exam_type="",

                    exam_api=exam_api
                )

                db.add(record)

                db.commit()

                processed += 1

                continue

            # ===================================
            # SAVE ALL EXAMS
            # ===================================

            for exam in exams:

                exam_data = (
                    parse_exam(
                        exam
                    )
                )

                # avoid duplicate

                exists = (
                    db.query(
                        StudentExam
                    )
                    .filter(
                        StudentExam.username
                        == username,

                        StudentExam.exam_id
                        == str(
                            exam_data[
                                "exam_id"
                            ]
                        )
                    )
                    .first()
                )

                if exists:
                    continue

                record = StudentExam(

                    name=student.get(
                        "name"
                    ),

                    username=username,

                    contact=student.get(
                        "contact"
                    ),

                    bearer_token=token,

                    student_id=str(
                        student_id
                    ),

                    exam_id=str(
                        exam_data[
                            "exam_id"
                        ]
                    ),

                    question_id=str(
                        exam_data[
                            "question_id"
                        ]
                    ),

                    subject=exam_data[
                        "subject"
                    ],

                    exam_date=exam_data[
                        "exam_date"
                    ],

                    start_time=exam_data[
                        "start_time"
                    ],

                    end_time=exam_data[
                        "end_time"
                    ],

                    exam_type=exam_data[
                        "exam_type"
                    ],

                    exam_api=exam_api,
                    reference_photo_url=reference_photo_url,
                    session_id=session_id
                )

                db.add(record)

            db.commit()

            processed += 1

            print(
                f"Done {processed}/{total_rows}"
            )

    finally:

        db.close()

    return RedirectResponse(
        "/dashboard",
        status_code=302
    )
from fastapi.responses import FileResponse
from sqlalchemy import func


# ==================================================
# DASHBOARD
# ==================================================

@app.get(
    "/dashboard",
    response_class=HTMLResponse
)
async def dashboard(
    request: Request,
    name: str = "",
    username: str = "",
    exam_date: str = "",
    subject: str = ""
):

    db = SessionLocal()

    try:

        query = db.query(
            StudentExam
        )

        # --------------------------
        # FILTER NAME
        # --------------------------

        if name:

            query = query.filter(
                StudentExam.name.ilike(
                    f"%{name}%"
                )
            )

        # --------------------------
        # FILTER ENROLLMENT
        # --------------------------

        if username:

            query = query.filter(
                StudentExam.username.ilike(
                    f"%{username}%"
                )
            )

        # --------------------------
        # FILTER DATE
        # --------------------------

        if exam_date:

            query = query.filter(
                StudentExam.exam_date
                == exam_date
            )

        # --------------------------
        # FILTER SUBJECT
        # --------------------------

        if subject:

            query = query.filter(
                StudentExam.subject
                == subject
            )

        rows = (
            query.order_by(
                StudentExam.exam_date.desc()
            )
            .all()
        )

        subjects = (

            db.query(
                StudentExam.subject
            )

            .distinct()

            .all()
        )

        total_students = (

            db.query(
                func.count(
                    StudentExam.id
                )
            )

            .scalar()
        )

        total_subjects = len(
            subjects
        )

        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={
                "request": request,

                "rows": rows,

                "subjects": subjects,

                "total_students":
                    total_students,

                "total_subjects":
                    total_subjects,

                "selected_subject":
                    subject,

                "selected_name":
                    name,

                "selected_username":
                    username,

                "selected_date":
                    exam_date,
                
            }
        )

    finally:

        db.close()


# ==================================================
# API ALL STUDENTS
# ==================================================

@app.get("/api/students")
def api_students():

    db = SessionLocal()

    try:

        rows = db.query(
            StudentExam
        ).all()

        result = []

        for row in rows:

            result.append({

                "name":
                    row.name,

                "username":
                    row.username,

                "subject":
                    row.subject,

                "exam_date":
                    row.exam_date,

                "student_id":
                    row.student_id,

                "exam_id":
                    row.exam_id,

                "question_id":
                    row.question_id,

                "token":
                    row.bearer_token,

                "session_id":
                    row.session_id
            })

        return result

    finally:

        db.close()


# ==================================================
# API SINGLE EXAM
# ==================================================

@app.get(
    "/api/exam/{exam_id}"
)
def exam_details(
    exam_id: str
):

    db = SessionLocal()

    try:

        rows = (

            db.query(
                StudentExam
            )

            .filter(
                StudentExam.exam_id
                == exam_id
            )

            .all()
        )

        result = []

        for row in rows:

            result.append({

                "name":
                    row.name,

                "username":
                    row.username,

                "subject":
                    row.subject,

                "exam_date":
                    row.exam_date,

                "student_id":
                    row.student_id,

                "exam_id":
                    row.exam_id,

                "question_id":
                    row.question_id,

                "token":
                    row.bearer_token
            })

        return result

    finally:

        db.close()


# ==================================================
# EXPORT EXCEL
# ==================================================

@app.get("/export")
def export_excel():

    db = SessionLocal()

    try:

        rows = db.query(
            StudentExam
        ).all()

        export_data = []

        for row in rows:

            export_data.append({

                "Name":
                    row.name,

                "Enrollment":
                    row.username,

                "Contact":
                    row.contact,

                "Subject":
                    row.subject,

                "Exam Date":
                    row.exam_date,

                "Start Time":
                    row.start_time,

                "End Time":
                    row.end_time,

                "Student ID":
                    row.student_id,

                "Exam ID":
                    row.exam_id,

                "Question ID":
                    row.question_id,

                "Bearer Token":
                    row.bearer_token,
                "session_id":
                    row.session_id
                
            })

        df = pd.DataFrame(
            export_data
        )

        export_file = (
            "student_export.xlsx"
        )

        df.to_excel(
            export_file,
            index=False
        )

        return FileResponse(

            export_file,

            media_type=(
                "application/"
                "vnd.openxmlformats-"
                "officedocument."
                "spreadsheetml.sheet"
            ),

            filename=export_file
        )

    finally:

        db.close()


# ==================================================
# DELETE ALL DATA
# ==================================================

@app.get("/delete-all")
def delete_all():

    db = SessionLocal()

    try:

        db.query(
            StudentExam
        ).delete()

        db.commit()

        return {
            "status":
                "success",

            "message":
                "All records deleted"
        }

    finally:

        db.close()


# ==================================================
# STATS API
# ==================================================

@app.get("/stats")
def stats():

    db = SessionLocal()

    try:

        total_records = (

            db.query(
                func.count(
                    StudentExam.id
                )
            )

            .scalar()
        )

        total_subjects = (

            db.query(
                StudentExam.subject
            )

            .distinct()

            .count()
        )

        return {

            "total_records":
                total_records,

            "total_subjects":
                total_subjects
        }

    finally:

        db.close()


@app.get("/phase-two/{record_id}")
async def exam_helper(
    request: Request,
    record_id: int
):

    db = SessionLocal()

    try:

        student = (
            db.query(StudentExam)
            .filter(
                StudentExam.id == record_id
            )
            .first()
        )

        if not student:

            return {
                "error": "Record not found"
            }
        print(student.question_id)
        questions_text, _ = get_questions(student.bearer_token, student.student_id, student.question_id)
        return templates.TemplateResponse(
            request=request,
            name="phaseTwo.html",

            context={
                "request": request,
                "data":{
                    "student_name":
                        student.name,

                    "enrollment":
                        student.username,

                    "token":
                        student.bearer_token,

                    "user_id":
                        student.student_id,

                    "exam_id":
                        student.exam_id,

                    "question_id":
                        student.question_id,

                    "subject":
                        student.subject,

                    "exam_date":
                        student.exam_date,

                    "start_time":
                        student.start_time,

                    "end_time":
                        student.end_time,

                    "questions":
                        questions_text
                }
            }
        )
    finally:
        db.close()

def get_questions(token, user_id, question_paper_id):
    headers = {
        "accept": "application/json",
        "authorization": f"Bearer {token}",
        "content-type": "application/json",
        "device": "WEB",
        "origin": "https://student.subhartidistance.com",
        "referer": "https://student.subhartidistance.com/",
        "user-agent": "Mozilla/5.0",
        "userid": user_id
    }

    urls = [
        f"https://backendnew.subhartidistance.com/student/question-paper/{question_paper_id}?page=-1",
        f"https://backend.subhartidde.com/student/question-paper/{question_paper_id}?page=-1",
        f"https://backend.subhartidistance.com/student/question-paper/{question_paper_id}?page=-1",
        f"https://backendnew.subhartidde.com/student/question-paper/{question_paper_id}?page=-1"
    ]
    last_exception = None
    for idx, question_url in enumerate(urls):
        print(f"[get_questions] Trying URL {idx+1}: {question_url}")
        try:
            r = requests.get(question_url, headers=headers, timeout=15)
            r.raise_for_status()
            data = r.json()
            all_questions = data.get("data", {}).get("data", [])
            objective_questions = [q for q in all_questions if q.get("type") == "OBJECTIVE"]

            questions_text = []
            for idx, q in enumerate(all_questions):
                qid = q.get("id", "---")
                question_text = q.get("question", "---")
                o1 = q.get("option_1", "N/A")
                o2 = q.get("option_2", "N/A")
                o3 = q.get("option_3", "N/A")
                o4 = q.get("option_4", "N/A")
                entry = f"Q{idx + 1} (QID: {qid})\n{question_text}\n  1. {o1}\n  2. {o2}\n  3. {o3}\n  4. {o4}\n---"
                questions_text.append(entry)
            print(f"[get_questions] Successfully fetched questions from URL {idx+1}")
            return "\n\n".join(questions_text), objective_questions
        except Exception as e:
            print(f"[get_questions] Failed on URL {idx+1}: {e}")
            last_exception = e
            continue
    print("[get_questions] All URLs failed.")
    raise last_exception

def submit_answers_stream(token, user_id, exam_id, answers):
    headers = {
        "accept": "application/json",
        "accept-language": "en-US,en;q=0.9",
        "authorization": f"Bearer {token}",
        "content-type": "application/json",
        "device": "WEB",
        "origin": "https://student.subhartidistance.com",
        "priority": "u=1, i",
        "referer": "https://student.subhartidistance.com/",
        "sec-ch-ua": '"Not)A;Brand";v="8", "Chromium";v="138", "Google Chrome";v="138"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-site",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
        "userid": user_id
    }
    

    answer_urls = [
        "https://backendnew.subhartidistance.com/student/exam-answer-objective",
        "https://backend.subhartidde.com/student/exam-answer-objective",
        "https://backend.subhartidistance.com/student/exam-answer-objective",
        "https://backendnew.subhartidde.com/student/exam-answer-objective"
    ]

    def submit_one(qid_str, opt_str):
        try:
            qid = int(qid_str)
            opt = int(opt_str)
        except Exception:
            print(f"[submit_answers_stream] Skipping invalid QID or Option: {qid_str} => {opt_str}")
            return f"Skipping invalid QID or Option: {qid_str} => {opt_str}\n"
        payload = {
            "objective_answer": opt,
            "schedule_exam_id": exam_id,
            "question_id": qid
        }
        last_error = None
        for idx, answer_url in enumerate(answer_urls):
            print(f"[submit_answers_stream] Trying URL {idx+1} for QID {qid}: {answer_url}")
            try:
                r = requests.post(answer_url, json=payload, headers=headers, timeout=10)
                if r.status_code == 200:
                    json_resp = r.json()
                    status = json_resp.get("status", "error")
                    msg = json_resp.get("message", "")
                    if status == "success":
                        print(f"[submit_answers_stream] QID {qid}: Submitted Option {opt} - SUCCESS on URL {idx+1}")
                        return f"QID {qid}: Submitted Option {opt} - SUCCESS\n"
                    else:
                        print(f"[submit_answers_stream] QID {qid}: ERROR: {msg} on URL {idx+1}")
                        return f"QID {qid}: Submitted Option {opt} - ERROR: {msg}\n"
                else:
                    last_error = f"QID {qid}: HTTP {r.status_code} error during submission to {answer_url}\n"
                    print(f"[submit_answers_stream] {last_error.strip()}")
            except Exception as e:
                last_error = f"QID {qid}: Exception during submission to {answer_url}: {str(e)}\n"
                print(f"[submit_answers_stream] {last_error.strip()}")
        print(f"[submit_answers_stream] QID {qid}: Submission failed for all endpoints.")
        return last_error or f"QID {qid}: Submission failed for all endpoints.\n"

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_qid = {}
        for qid_str, opt_str in answers.items():
            future = executor.submit(submit_one, qid_str, opt_str)
            future_to_qid[future] = qid_str
            time.sleep(0.3)  # Stagger each submission by 0.5 seconds
        for future in concurrent.futures.as_completed(future_to_qid):
            result = future.result()
            yield result
            yield "\n"  # Encourage flush to frontend

def submit_subjective_answers_stream(token, user_id, exam_id, answers):

    headers = {
        "accept": "application/json",
        "accept-language": "en-US,en;q=0.8",
        "authorization": f"Bearer {token}",
        "device": "WEB",
        "origin": "https://student.subhartidistance.com",
        "referer": "https://student.subhartidistance.com/",
        "user-agent": "Mozilla/5.0",
        "userid": str(user_id)
    }

    base_urls = [
        "https://backendnew.subhartidistance.com",
        "https://backend.subhartidistance.com",
        "https://backend.subhartidde.com",
        "https://backendnew.subhartidde.com"
    ]

    def upload_image(image_path):

        last_error = None

        for idx, base_url in enumerate(base_urls):

            upload_url = f"{base_url}/student/file-upload"

            upload_headers = headers.copy()

            print(f"[Subjective] Trying upload URL {idx + 1}: {upload_url}")

            try:
                with open(image_path, "rb") as image_file:

                    files = {
                        "file": (
                            os.path.basename(image_path),
                            image_file,
                            "image/jpeg"
                        )
                    }

                    data = {
                        "type": "UPLOAD_SUBJECTIVE_ANSWER",
                        "fileType": "NORMAL"
                    }

                    response = requests.post(
                        upload_url,
                        headers=upload_headers,
                        data=data,
                        files=files,
                        timeout=60
                    )

                response.raise_for_status()

                result = response.json()

                if result.get("status") == "success":

                    image_url = result.get("data", {}).get("url")

                    if image_url:
                        print(
                            f"[Subjective] Image uploaded successfully "
                            f"on URL {idx + 1}"
                        )
                        return image_url

                last_error = result.get(
                    "message", "Image upload failed"
                )

            except Exception as e:

                last_error = str(e)

            print(
                f"[Subjective] Upload failed on URL {idx + 1}: "
                f"{last_error}"
            )

        raise Exception(
            f"Image upload failed on all endpoints. Last error: {last_error}"
        )

    def submit_answer(image_url, qid):

        payload = {
            "subjective_answer": image_url,
            "schedule_exam_id": int(exam_id),
            "question_id": qid
        }

        last_error = None

        for idx, base_url in enumerate(base_urls):

            submit_url = f"{base_url}/student/exam-answer-subjective"

            print(
                f"[Subjective] Trying submission URL {idx + 1}: "
                f"{submit_url}"
            )

            try:

                response = requests.post(
                    submit_url,
                    json=payload,
                    headers={
                        **headers,
                        "content-type": "application/json"
                    },
                    timeout=30
                )

                response.raise_for_status()

                result = response.json()

                if result.get("status") == "success":
                    return True, ""

                last_error = result.get(
                    "message", "Subjective submission failed"
                )

            except Exception as e:

                last_error = str(e)

            print(
                f"[Subjective] Submission failed on URL {idx + 1}: "
                f"{last_error}"
            )

        return False, last_error

    def submit_one(qid_str, answer_text):

        try:
            qid = int(qid_str)
        except (ValueError, TypeError):
            return f"Skipping invalid QID: {qid_str}\n"

        if not isinstance(answer_text, str) or not answer_text.strip():
            return f"QID {qid}: Subjective answer is empty.\n"

        try:

            print(
                f"[Subjective] QID {qid}: Generating handwritten image..."
            )

            image_path = generate_note(answer_text)

            if not image_path or not os.path.isfile(image_path):
                return f"QID {qid}: Image generation failed.\n"

            print(f"[Subjective] QID {qid}: Image generated.")

            image_url = upload_image(image_path)

            print(f"[Subjective] QID {qid}: Image uploaded.")

            success, error = submit_answer(image_url, qid)

            if success:
                return (
                    f"QID {qid}: Subjective answer submitted successfully.\n"
                    f"Image URL: {image_url}\n"
                )

            return f"QID {qid}: Submission failed - {error}\n"

        except Exception as e:

            return f"QID {qid}: Processing error - {str(e)}\n"

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:

        futures = {}

        for qid, answer_text in answers.items():

            future = executor.submit(
                submit_one,
                qid,
                answer_text
            )

            futures[future] = qid

            time.sleep(0.3)

        for future in concurrent.futures.as_completed(futures):

            try:
                yield future.result()

            except Exception as e:
                yield f"Unexpected error: {str(e)}\n"

            yield "\n"

def split_answers(answers, all_questions):

    objective_ids = {
        str(q["id"])
        for q in all_questions
        if q.get("type") == "OBJECTIVE"
    }

    subjective_ids = {
        str(q["id"])
        for q in all_questions
        if q.get("type") == "SUBJECTIVE"
    }

    objective_answers = {}
    subjective_answers = {}

    for qid, answer in answers.items():

        qid = str(qid)

        if qid in objective_ids:
            objective_answers[qid] = answer

        elif qid in subjective_ids:
            subjective_answers[qid] = answer

        else:
            print(f"[WARNING] Unknown question ID: {qid}")

    return objective_answers, subjective_answers

from fastapi import Request
from fastapi.responses import StreamingResponse
import json

@app.get("/phase-three/{record_id}", response_class=HTMLResponse)
async def phase_three_page(request: Request, record_id: int):

    db = SessionLocal()

    try:
        student = (
            db.query(StudentExam)
            .filter(StudentExam.id == record_id)
            .first()
        )

        if not student:
            return HTMLResponse(
                "Student record not found",
                status_code=404
            )

        return templates.TemplateResponse(
            request=request,
            name="phaseThree.html",
            context={
                "request": request,
                "record_id": student.id,
                "student_name": student.name,
                "username": student.username,
                "subject": student.subject,
                "schedule_exam_id": student.exam_id,
                "session_id": student.session_id
            }
        )

    finally:
        db.close()

@app.post("/submit")
async def submit(request: Request):

    data = await request.json()

    token = data.get("token")
    user_id = data.get("user_id")
    exam_id = data.get("exam_id")

    # question_id in your existing frontend represents question paper ID.
    question_paper_id = (
        data.get("question_paper_id")
        or data.get("question_id")
    )

    answer_json_str = data.get("answer_json")

    # Validate required fields
    if not all([token, user_id, exam_id, question_paper_id]):
        return {
            "status": "error",
            "message": "Missing token, user_id, exam_id or question_paper_id."
        }

    if not answer_json_str:
        return {
            "status": "error",
            "message": "Answer JSON is missing."
        }

    try:
        # Handle both JSON string and dictionary
        if isinstance(answer_json_str, str):
            answers = json.loads(answer_json_str)
        else:
            answers = answer_json_str

        # Handle nested answer_json payload
        if isinstance(answers, dict) and "answer_json" in answers:
            nested_answers = answers["answer_json"]

            if isinstance(nested_answers, str):
                answers = json.loads(nested_answers)
            else:
                answers = nested_answers

        if not isinstance(answers, dict):
            raise ValueError("Answer JSON must be an object.")

    except (json.JSONDecodeError, ValueError, TypeError) as e:
        return {
            "status": "error",
            "message": f"Invalid answer JSON: {str(e)}"
        }

    print("[SUBMIT] User ID:", user_id)
    print("[SUBMIT] Exam ID:", exam_id)
    print("[SUBMIT] Question Paper ID:", question_paper_id)
    print("[SUBMIT] Total Answers:", len(answers))

    def generate():

        try:
            yield "Starting Phase 2 submission...\n\n"

            # STEP 1: Fetch question paper
            yield "[STEP 1] Fetching question paper...\n"

            questions_text, objective_questions = get_questions(
                token,
                user_id,
                question_paper_id
            )

            if not objective_questions:
                objective_questions = []

            # STEP 2: Identify question types
            objective_ids = {
                str(question["id"])
                for question in objective_questions
                if question.get("id") is not None
            }

            objective_answers = {}
            subjective_answers = {}

            for qid, answer in answers.items():

                qid = str(qid)

                if qid in objective_ids:
                    objective_answers[qid] = answer
                else:
                    # Remaining IDs are treated as subjective
                    subjective_answers[qid] = answer

            yield "\n[STEP 2] Answer classification completed.\n"

            yield (
                f"Objective questions: {len(objective_answers)}\n"
            )

            yield (
                f"Subjective questions: {len(subjective_answers)}\n\n"
            )

            # STEP 3: Submit objective answers
            if objective_answers:

                yield "[STEP 3] Submitting objective answers...\n"

                yield from submit_answers_stream(
                    token,
                    user_id,
                    exam_id,
                    objective_answers
                )

            else:
                yield "[STEP 3] No objective answers to submit.\n"

            # STEP 4: Submit subjective answers
            if subjective_answers:

                yield "\n[STEP 4] Generating and submitting subjective answers...\n"

                yield from submit_subjective_answers_stream(
                    token,
                    user_id,
                    exam_id,
                    subjective_answers
                )

            else:
                yield "[STEP 4] No subjective answers to submit.\n"

            yield "\n[COMPLETE] Phase 2 processing finished.\n"

        except Exception as e:

            print("[SUBMIT ERROR]", str(e))

            yield f"\n[ERROR] Phase 2 processing failed: {str(e)}\n"

    return StreamingResponse(
        generate(),
        media_type="text/plain"
    )

@app.post("/phaseThree/Submit/{record_id}")
async def start_flow(
    record_id: int,
    image: UploadFile = File(...)
):
    db = SessionLocal()

    try:
        # Fetch student record from database
        student_record = (
            db.query(StudentExam)
            .filter(StudentExam.id == record_id)
            .first()
        )

        if not student_record:
            raise HTTPException(
                status_code=404,
                detail="Student record not found"
            )

        token = student_record.bearer_token
        user_id = str(student_record.student_id)
        exam_id = str(student_record.exam_id)
        session_id = student_record.session_id

        if not all([token, user_id, exam_id, session_id]):
            raise HTTPException(
                status_code=400,
                detail="Required student exam details are missing"
            )

        # Validate image
        if image.content_type not in ["image/jpeg", "image/png"]:
            raise HTTPException(
                status_code=400,
                detail="Only JPG and PNG images are allowed"
            )

        image_bytes = await image.read()

        if not image_bytes:
            raise HTTPException(
                status_code=400,
                detail="No image received"
            )

        if len(image_bytes) > 5 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="Image size must be below 5 MB"
            )

        # Convert image to Base64 data URL
        encoded_image = base64.b64encode(
            image_bytes
        ).decode("utf-8")

        image_data_url = (
            f"data:{image.content_type};base64,{encoded_image}"
        )

        # Execute Phase 3
        result = finish_exam(
            token=token,
            user_id=user_id,
            schedule_exam_id=exam_id,
            session_id=session_id,
            image_data_url=image_data_url
        )

        return JSONResponse(
            status_code=200 if result.get("success") else 400,
            content=result
        )

    except HTTPException:
        raise

    except Exception as e:
        print("PHASE 3 ERROR:", str(e))

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": str(e)
            }
        )

    finally:
        db.close()


@app.get("/phase-one/{record_id}", response_class=HTMLResponse)
async def phase_one_page(request: Request, record_id: int):

    db = SessionLocal()

    try:
        student = db.query(StudentExam).filter(
            StudentExam.id == record_id
        ).first()

        if not student:
            return HTMLResponse(
                "Student record not found",
                status_code=404
            )

        return templates.TemplateResponse(
            request=request,
            name="phaseOne.html",
            context={
                "student": student
            }
        )

    finally:
        db.close()

# ==================================================
# PHASE ONE - FACE ANALYSIS
# ==================================================

FACE_AUTH_BASE_URL = "https://backend-python-exam-new.subhartidistance.com"


@app.post("/phase-one/analyze")
async def phase_one_analyze(
    record_id: int = Form(...),
    image: UploadFile = File(...)
):

    db = SessionLocal()

    try:

        # 1. Fetch student record
        student = (
            db.query(StudentExam)
            .filter(StudentExam.id == record_id)
            .first()
        )

        if not student:
            return JSONResponse(
                status_code=404,
                content={"message": "Student record not found"}
            )

        # 2. Validate student information
        if not student.student_id:
            return JSONResponse(
                status_code=400,
                content={"message": "Student ID is missing"}
            )

        if not student.question_id:
            return JSONResponse(
                status_code=400,
                content={"message": "Schedule Exam ID is missing"}
            )

        if not student.reference_photo_url:
            return JSONResponse(
                status_code=400,
                content={"message": "Reference photo URL is missing"}
            )

        # 3. Read uploaded analysis image
        image_bytes = await image.read()

        if not image_bytes:
            return JSONResponse(
                status_code=400,
                content={"message": "Uploaded image is empty"}
            )

        # 4. Convert image to Base64
        frame_b64 = base64.b64encode(
            image_bytes
        ).decode("utf-8")

        # 5. Generate session ID
        session_id = student.session_id

        # 6. Prepare actual Face Analysis payload
        payload = {
            "frame_b64": frame_b64,
            "reference_photo_url": student.reference_photo_url,
            "student_id": int(student.student_id),
            "session_id": session_id,
            "run_object_detection": True
        }

        # 7. Headers confirmed from HAR
        headers = {
            "accept": "*/*",
            "content-type": "application/json",
            "origin": "https://student.subhartidistance.com",
            "referer": "https://student.subhartidistance.com/"
        }

        # 8. Call Face Authentication API
        api_url = (
            f"{FACE_AUTH_BASE_URL}/api/v1/analyze"
        )

        response = requests.post(
            api_url,
            json=payload,
            headers=headers,
            timeout=60
        )

        try:
            result = response.json()
        except ValueError:
            result = {
                "message": response.text
            }

        # 9. Return actual API response
        return JSONResponse(
            status_code=response.status_code,
            content=result
        )

    except requests.RequestException as e:

        return JSONResponse(
            status_code=502,
            content={
                "message": "Face Authentication API request failed",
                "error": str(e)
            }
        )

    except Exception as e:

        return JSONResponse(
            status_code=500,
            content={
                "message": "Face analysis failed",
                "error": str(e)
            }
        )

    finally:
        db.close()


# ==================================================
# PHASE ONE - LIVENESS VERIFICATION
# ==================================================

@app.post("/phase-one/liveness")
async def phase_one_liveness(
    record_id: int = Form(...),
    center_images: list[UploadFile] = File(...),
    left_images: list[UploadFile] = File(...),
    right_images: list[UploadFile] = File(...)
):

    db = SessionLocal()

    try:

        # 1. Fetch student
        student = (
            db.query(StudentExam)
            .filter(StudentExam.id == record_id)
            .first()
        )

        if not student:
            return JSONResponse(
                status_code=404,
                content={"message": "Student record not found"}
            )

        # 2. Validate student data
        if not student.student_id:
            return JSONResponse(
                status_code=400,
                content={"message": "Student ID is missing"}
            )

        if not student.question_id:
            return JSONResponse(
                status_code=400,
                content={"message": "Schedule Exam ID is missing"}
            )

        if not student.reference_photo_url:
            return JSONResponse(
                status_code=400,
                content={"message": "Reference photo URL is missing"}
            )

        # 3. Validate image counts
        if (
            len(center_images) != 4
            or len(left_images) != 4
            or len(right_images) != 4
        ):
            return JSONResponse(
                status_code=400,
                content={
                    "message": "Exactly four images are required for each direction."
                }
            )

        # 4. Convert uploaded images to Base64
        async def convert_images(files):

            frames = []

            for file in files:

                image_bytes = await file.read()

                if not image_bytes:
                    raise ValueError(
                        f"Empty image received: {file.filename}"
                    )

                frames.append(
                    base64.b64encode(
                        image_bytes
                    ).decode("utf-8")
                )

            return frames

        center_frames = await convert_images(center_images)
        left_frames = await convert_images(left_images)
        right_frames = await convert_images(right_images)

        # 5. Session ID
        session_id = f"SUB_{student.session_id}"

        # 6. Prepare confirmed HAR payload
        payload = {
            "session_id": session_id,
            "student_id": int(student.student_id),
            "reference_photo_url": student.reference_photo_url,
            "steps": [
                {
                    "name": "center",
                    "frames_b64": center_frames
                },
                {
                    "name": "left",
                    "frames_b64": left_frames
                },
                {
                    "name": "right",
                    "frames_b64": right_frames
                }
            ]
        }

        # 7. API headers
        headers = {
            "accept": "*/*",
            "content-type": "application/json",
            "origin": "https://student.subhartidistance.com",
            "referer": "https://student.subhartidistance.com/"
        }

        # 8. Call actual liveness API
        api_url = (
            f"{FACE_AUTH_BASE_URL}/api/v1/liveness-check"
        )

        response = requests.post(
            api_url,
            json=payload,
            headers=headers,
            timeout=120
        )

        try:
            result = response.json()
        except ValueError:
            result = {
                "message": response.text
            }

        # 9. Return actual API response
        return JSONResponse(
            status_code=response.status_code,
            content=result
        )

    except ValueError as e:

        return JSONResponse(
            status_code=400,
            content={"message": str(e)}
        )

    except requests.RequestException as e:

        return JSONResponse(
            status_code=502,
            content={
                "message": "Liveness API request failed",
                "error": str(e)
            }
        )

    except Exception as e:

        return JSONResponse(
            status_code=500,
            content={
                "message": "Liveness verification failed",
                "error": str(e)
            }
        )

    finally:
        db.close()


# ==================================================
# PHASE ONE - START EXAM
# ==================================================



@app.post("/phase-one/start-exam")
async def phase_one_start_exam(
    record_id: int = Form(...),
    image: UploadFile = File(...)
):
    db = SessionLocal()
    image_path = None

    try:
        # 1. Fetch student record
        student = (
            db.query(StudentExam)
            .filter(StudentExam.id == record_id)
            .first()
        )

        if not student:
            return JSONResponse(
                status_code=404,
                content={
                    "success": False,
                    "message": "Student record not found."
                }
            )

        # 2. Validate student details
        if not student.bearer_token or not student.student_id:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": "Student credentials are missing."
                }
            )

        if not student.question_id or not student.reference_photo_url:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": "Schedule Exam ID or reference photo is missing."
                }
            )

        # 3. Validate uploaded selfie
        if not image.content_type or not image.content_type.startswith("image/"):
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": "Please upload a valid image."
                }
            )

        image_bytes = await image.read()

        if not image_bytes:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": "Uploaded selfie is empty."
                }
            )

        # 4. Save selfie temporarily
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)

        extension = os.path.splitext(image.filename or "")[1] or ".jpg"

        filename = f"exam_start_{record_id}_{uuid.uuid4().hex}{extension}"
        image_path = os.path.join(UPLOAD_FOLDER, filename)

        with open(image_path, "wb") as file:
            file.write(image_bytes)

        # 5. Execute Phase 1 - Steps 3 to 6
        result = run_phase_one(
            token=student.bearer_token,
            user_id=student.student_id,
            student_id=int(student.student_id),
            schedule_exam_id=student.exam_id,
            session_id=student.session_id,
            reference_photo_url=student.reference_photo_url,
            exam_start_image_path=image_path
        )

        return JSONResponse(
            status_code=200 if result.get("success") else 400,
            content=result
        )

    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "message": str(e)
            }
        )

    finally:
        # 6. Remove temporary selfie
        if image_path and os.path.exists(image_path):
            os.remove(image_path)

        db.close()



@app.post("/refresh-tokens")
async def refresh_tokens():
    db = SessionLocal()

    try:
        records = (
            db.query(
                StudentExam.username,
                StudentExam.contact
            )
            .filter(
                StudentExam.username.isnot(None),
                StudentExam.contact.isnot(None)
            )
            .distinct()
            .all()
        )

        success_count = 0
        failed_count = 0
        results = []

        for username, contact in records:
            try:
                if not username or not contact:
                    failed_count += 1
                    continue

                # Contact number is the password
                login_result, api_used = login_student(
                    username,
                    contact
                )

                if (
                    login_result.get("status") == "success"
                    and login_result.get("data", {}).get("token")
                ):
                    new_token = login_result["data"]["token"]

                    # Update every exam record for this student
                    db.query(StudentExam).filter(
                        StudentExam.username == username
                    ).update(
                        {"bearer_token": new_token},
                        synchronize_session=False
                    )

                    success_count += 1

                    results.append({
                        "username": username,
                        "status": "success",
                        "api": api_used
                    })

                else:
                    failed_count += 1
                    results.append({
                        "username": username,
                        "status": "failed",
                        "message": login_result.get(
                            "message", "Login failed"
                        )
                    })

            except Exception as e:
                failed_count += 1
                results.append({
                    "username": username,
                    "status": "failed",
                    "message": str(e)
                })

        db.commit()

        return {
            "status": "success",
            "total_students": len(records),
            "refreshed": success_count,
            "failed": failed_count,
            "results": results
        }

    except Exception as e:
        db.rollback()
        return {
            "status": "error",
            "message": str(e)
        }

    finally:
        db.close()

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=4000,
        reload=True
    )

