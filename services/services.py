# services.py

import requests

# ==================================================
# LOGIN APIs
# ==================================================

LOGIN_URL_MAIN = "https://backend.subhartidistance.com/student/login"
LOGIN_URL_BACKUP = "https://backendnew.subhartidistance.com/student/login"

# ==================================================
# EXAM APIs
# ==================================================

EXAM_URL_MAIN = (
    "https://backend.subhartidistance.com/student/schedule-exam-subjects"
)

EXAM_URL_BACKUP = (
    "https://backendnew.subhartidistance.com/student/schedule-exam-subjects"
)

# ==================================================
# COMMON HEADERS
# ==================================================

BASE_HEADERS = {
    "accept": "application/json",
    "content-type": "application/json",
    "device": "WEB",
    "origin": "https://student.subhartidistance.com",
    "referer": "https://student.subhartidistance.com/",
    "user-agent": (
        "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/143.0.0.0 Mobile Safari/537.36"
    ),
}

BASE_URLS = [
    "https://backendnew.subhartidistance.com",
    "https://backend.subhartidistance.com",
]

TIMEOUT = 20


def headers(token, user_id):
    return {
        "accept": "application/json",
        "authorization": f"Bearer {token}",
        "content-type": "application/json",
        "device": "WEB",
        "userid": str(user_id),
    }


def request_api(method, endpoint, **kwargs):
    last_error = None

    for base_url in BASE_URLS:
        url = f"{base_url}{endpoint}"

        try:
            response = requests.request(
                method=method,
                url=url,
                timeout=TIMEOUT,
                **kwargs
            )

            if response.ok:
                return response

            if response.status_code in [404, 500, 502, 503]:
                continue

            return response

        except requests.exceptions.RequestException as e:
            last_error = e

    raise Exception(f"All servers failed. Last error: {last_error}")

# ==================================================
# LOGIN STUDENT
# ==================================================

def login_student(username, password):
    """
    Login student from main api first
    then backup api.

    Returns:
    (
        response_json,
        api_used
    )
    """

    payload = {
        "username": username,
        "password": str(password).split(".")[0],
    }
    print(payload)
    # -----------------------------
    # MAIN API
    # -----------------------------
    try:

        response = requests.post(
            LOGIN_URL_MAIN,
            json=payload,
            headers=BASE_HEADERS,
            timeout=20,
        )

        data = (
            response.json()
            if response.content
            else {}
        )

        if data.get("status") == "success":
            return data, "MAIN_API"

    except Exception:
        pass

    # -----------------------------
    # BACKUP API
    # -----------------------------
    try:

        response = requests.post(
            LOGIN_URL_BACKUP,
            json=payload,
            headers=BASE_HEADERS,
            timeout=20,
        )

        data = (
            response.json()
            if response.content
            else {}
        )

        if data.get("status") == "success":
            return data, "BACKUP_API"

        return data, "FAILED"

    except Exception as e:

        return {
            "status": "error",
            "message": str(e),
        }, "FAILED"

# ==================================================
# STUDENT PROFILE
# ==================================================

def fetch_student_profile(token, student_id):
    """
    Fetch student profile from main API first,
    then backup API.

    Returns:
    (
        photo_url,
        api_used,
        session_id
    )
    """

    headers = BASE_HEADERS.copy()
    headers["authorization"] = f"Bearer {token}"
    headers["userid"] = str(student_id)

    # Automatically use existing API hosts
    profile_urls = [
        (url.rsplit("/student/", 1)[0] + "/student/student", name)
        for name, url in [
            ("MAIN_API", LOGIN_URL_MAIN),
            ("BACKUP_API", LOGIN_URL_BACKUP)
        ]
    ]

    for url, api_name in profile_urls:
        try:
            response = requests.get(
                url,
                headers=headers,
                timeout=20
            )

            response.raise_for_status()
            data = response.json()

            if data.get("status") == "success":

                photo_url = (
                    data.get("data", {})
                    .get("student_photograph", {})
                    .get("url")
                )
                session_id=(
                    data.get("data", {})
                    .get("session_id")
                )

                if photo_url:
                    return photo_url, api_name,session_id

        except Exception as e:
            print(f"{api_name} failed: {e}")

    return None, "FAILED"

# ==================================================
# EXAM SCHEDULE
# ==================================================

def fetch_exam_schedule(
    token,
    student_id,
):
    """
    Fetch exam schedule

    Returns:
    (
        exams,
        api_used
    )
    """

    headers = BASE_HEADERS.copy()

    headers["authorization"] = f"Bearer {token}"

    headers["userid"] = str(student_id)

    # -----------------------------
    # MAIN API
    # -----------------------------
    try:

        response = requests.get(
            EXAM_URL_MAIN,
            headers=headers,
            timeout=20,
        )

        response.raise_for_status()

        data = response.json()

        exams = (
            data
            .get("data", {})
            .get("data", [])
        )

        if exams:
            return exams, "MAIN_API"

    except Exception:
        pass

    # -----------------------------
    # BACKUP API
    # -----------------------------
    try:

        response = requests.get(
            EXAM_URL_BACKUP,
            headers=headers,
            timeout=20,
        )

        response.raise_for_status()

        data = response.json()

        exams = (
            data
            .get("data", {})
            .get("data", [])
        )

        if exams:
            return exams, "BACKUP_API"

    except Exception:
        pass

    return [], "NO_EXAM"

# =====================================================
# API Functions
# =====================================================

def exam_status(token, user_id, exam_id,session_id):
    urls = [
        "https://backendnew.subhartidistance.com",
        "https://backend.subhartidistance.com"
    ]

    for base_url in urls:
        try:
            response = requests.get(
                f"{base_url}/student/exam-status/{exam_id}?session_id={session_id}",
                headers=headers(token, user_id),
                timeout=20
            )

            # Success
            if response.status_code == 200:
                return response.json()

            # If not found on this server, try the next one
            if response.status_code == 404:
                continue

        except requests.exceptions.RequestException:
            continue

    # If both servers return 404 or are unreachable
    return {
        "status": "pending"
    }


def create_exam_status(token, user_id, schedule_exam_id,session_id):
    payload = {
        "schedule_exam_id": schedule_exam_id,
        "session_id": session_id,
    }

    response = request_api(
        "POST",
        "/student/exam-status",
        headers=headers(token, user_id),
        json=payload,
    )
    print("#########################")
    print("CREATE STATUS HTTP:", response.status_code)
    print("CREATE STATUS BODY:", response.text)

    
    return response.json()

def upload_start_selfie(image_base64, token, user_id, file_type="STUDENT_EXAM_START"):
    """
    Upload exam start selfie.
    image_base64: Base64 image string, preferably data:image/jpeg;base64,...
    """

    files = {
        "file": (None, image_base64),
    }

    data = {
        "type": file_type,
        "fileType": "BASE64",
    }

    upload_headers = headers(token, user_id)
    upload_headers.pop("content-type", None)

    response = request_api(
        "POST",
        "/student/file-upload",
        headers=upload_headers,
        data=data,
        files=files,
    )
    print("CREATE STATUS HTTP:", response.status_code)
    print("CREATE STATUS BODY:", response.text)
    return response.json()

def update_exam_start_image(
    token,
    user_id,
    schedule_exam_id,
    image_url,
    latitude=None,
    longitude=None,
    location_accuracy=None,
    location=None,
):
    payload = {
        "url": image_url,
        "image_type": "STUDENT_EXAM_START",
        "latitude": latitude,
        "longitude": longitude,
        "location_accuracy": location_accuracy,
        "location": location,
    }

    response = request_api(
        "PUT",
        f"/student/exam-status-student-image/{schedule_exam_id}",
        headers=headers(token, user_id),
        json=payload,
    )
    print("CREATE STATUS HTTP:", response.status_code)
    print("CREATE STATUS BODY:", response.text)
    return response.json()
# ==================================================
# HELPER FUNCTION
# ==================================================

def parse_exam(exam):
    """
    Convert api response
    into readable format
    """

    subject = exam.get(
        "subject",
        {}
    )

    start_time = (
        f"{exam.get('start_hour')}:" +
        f"{exam.get('start_minute')} "
        f"{exam.get('start_meridiem')}"
    )

    end_time = (
        f"{exam.get('end_hour')}:" +
        f"{exam.get('end_minute')} "
        f"{exam.get('end_meridiem')}"
    )

    return {
        "exam_id": exam.get("id"),
        "question_id": exam.get("unique_id"),
        "subject": subject.get("name"),
        "exam_date": exam.get("date"),
        "start_time": start_time,
        "end_time": end_time,
        "exam_type": exam.get(
            "subject_exam_type"
        ),
    }