
import base64
import mimetypes
from pathlib import Path

import requests

from .services import (
    request_api, 
    headers,
    create_exam_status,
    upload_start_selfie,
    update_exam_start_image,
    exam_status
)


# =====================================================
# FACE AUTHENTICATION API
# =====================================================

FACE_AUTH_BASE_URL = (
    "https://backend-python-exam-new.subhartidistance.com"
)

FACE_AUTH_TIMEOUT = 60


# =====================================================
# COMMON HELPERS
# =====================================================

def image_to_base64(image_path):
    """
    Read a local image and return raw base64.
    Used by analyze and liveness APIs.
    """

    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(
            f"Image not found: {image_path}"
        )

    with open(image_path, "rb") as image:
        return base64.b64encode(
            image.read()
        ).decode("utf-8")


def image_to_data_url(image_path):
    """
    Convert image to data URL.
    Used by student/file-upload API.
    """

    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(
            f"Image not found: {image_path}"
        )

    mime_type, _ = mimetypes.guess_type(
        str(image_path)
    )

    if not mime_type:
        mime_type = "image/jpeg"

    encoded_image = image_to_base64(image_path)

    return f"data:{mime_type};base64,{encoded_image}"


def response_json(response):
    """
    Validate and return API JSON response.
    """

    response.raise_for_status()

    try:
        return response.json()

    except ValueError:
        raise Exception(
            "API returned an invalid JSON response."
        )


# =====================================================
# STEP 1: FACE ANALYSIS
# =====================================================

def analyze_face(
    image_path,
    reference_photo_url,
    student_id,
    session_id,
):
    """
    Analyze uploaded student image.

    API:
    POST /api/v1/analyze
    """

    payload = {
        "frame_b64": image_to_base64(image_path),
        "reference_photo_url": reference_photo_url,
        "student_id": student_id,
        "session_id": session_id,
        "run_object_detection": True,
    }

    response = requests.post(
        f"{FACE_AUTH_BASE_URL}/api/v1/analyze",
        json=payload,
        headers={
            "accept": "*/*",
            "content-type": "application/json",
        },
        timeout=FACE_AUTH_TIMEOUT,
    )
    print("CREATE STATUS HTTP:", response.status_code)
    print("CREATE STATUS BODY:", response.text)
    return response_json(response)


# =====================================================
# STEP 2: LIVENESS CHECK
# =====================================================

def liveness_check(
    center_images,
    left_images,
    right_images,
    reference_photo_url,
    student_id,
    session_id,
):
    """
    Perform liveness verification.

    Expected:
    4 center images
    4 left images
    4 right images

    Total: 12 images

    API:
    POST /api/v1/liveness-check
    """

    if len(center_images) != 4:
        raise ValueError(
            "Exactly 4 center images are required."
        )

    if len(left_images) != 4:
        raise ValueError(
            "Exactly 4 left images are required."
        )

    if len(right_images) != 4:
        raise ValueError(
            "Exactly 4 right images are required."
        )

    payload = {
        "session_id": f"SUB_{session_id}",
        "student_id": student_id,
        "reference_photo_url": reference_photo_url,

        "steps": [
            {
                "name": "center",
                "frames_b64": [
                    image_to_base64(path)
                    for path in center_images
                ],
            },
            {
                "name": "left",
                "frames_b64": [
                    image_to_base64(path)
                    for path in left_images
                ],
            },
            {
                "name": "right",
                "frames_b64": [
                    image_to_base64(path)
                    for path in right_images
                ],
            },
        ],
    }

    response = requests.post(
        f"{FACE_AUTH_BASE_URL}/api/v1/liveness-check",
        json=payload,
        headers={
            "accept": "*/*",
            "content-type": "application/json",
        },
        timeout=FACE_AUTH_TIMEOUT,
    )

    return response_json(response)


# =====================================================
# STEP 3: CREATE EXAM STATUS
# =====================================================


# =====================================================
# COMPLETE PHASE ONE FLOW
# =====================================================


# def run_phase_one(
#     token,
#     user_id,
#     student_id,
#     schedule_exam_id,
#     session_id,
#     reference_photo_url,
#     # analyze_image_path,
#     # center_images,
#     # left_images,
#     # right_images,
#     exam_start_image_path,
#     location=None,
# ):
#     """
#     Complete Phase 1 execution.

#     1. Face Analysis
#     2. Liveness Verification
#     3. Create Exam Status
#     4. Upload Exam Start Selfie
#     5. Update Student Exam Image
#     6. Verify Exam Status
#     """

#     results = {}

#     try:
#         # STEP 1: FACE ANALYSIS
#         # analysis = analyze_face(
#         #     image_path=analyze_image_path,
#         #     reference_photo_url=reference_photo_url,
#         #     student_id=student_id,
#         #     session_id=session_id,
#         # )

#         # results["face_analysis"] = analysis

#         # if not analysis.get("face_detected"):
#         #     return {
#         #         "success": False,
#         #         "stage": "face_analysis",
#         #         "message": "No face detected.",
#         #         "results": results,
#         #     }

#         # if not analysis.get("face_match"):
#         #     return {
#         #         "success": False,
#         #         "stage": "face_analysis",
#         #         "message": "Student face does not match.",
#         #         "results": results,
#         #     }

#         # # STEP 2: LIVENESS CHECK
#         # liveness = liveness_check(
#         #     center_images=center_images,
#         #     left_images=left_images,
#         #     right_images=right_images,
#         #     reference_photo_url=reference_photo_url,
#         #     student_id=student_id,
#         #     session_id=session_id,
#         # )

#         # results["liveness"] = liveness

#         # if not liveness.get("passed"):
#         #     return {
#         #         "success": False,
#         #         "stage": "liveness",
#         #         "message": liveness.get(
#         #             "message",
#         #             "Liveness verification failed.",
#         #         ),
#         #         "reason": liveness.get("reason"),
#         #         "results": results,
#         #     }

#         # STEP 3: CREATE EXAM STATUS
#         create_result = create_exam_status(
#             token,
#             user_id,
#             schedule_exam_id,
#         )

#         results["create_exam_status"] = create_result

#         if create_result.get("status") != "success":
#             return {
#                 "success": False,
#                 "stage": "create_exam_status",
#                 "message": "Could not create exam status.",
#                 "results": results,
#             }

#         # STEP 4: UPLOAD EXAM START SELFIE
#         image_data = image_to_data_url(exam_start_image_path)

#         upload_result = upload_start_selfie(
#             image_data,
#             token,
#             user_id,
#         )

#         results["image_upload"] = upload_result

#         image_url = upload_result.get("url")

#         if not image_url and isinstance(upload_result.get("data"), dict):
#             image_url = upload_result["data"].get("url")

#         if not image_url:
#             return {
#                 "success": False,
#                 "stage": "image_upload",
#                 "message": "Image URL was not returned by API.",
#                 "results": results,
#             }

#         # STEP 5: UPDATE STUDENT EXAM IMAGE
#         location = location or {}

#         update_result = update_exam_start_image(
#             token,
#             user_id,
#             schedule_exam_id,
#             image_url,
#             location.get("latitude"),
#             location.get("longitude"),
#             location.get("location_accuracy"),
#             location.get("location"),
#         )

#         results["update_exam_image"] = update_result

#         if update_result.get("status") != "success":
#             return {
#                 "success": False,
#                 "stage": "update_exam_image",
#                 "message": "Could not update student exam image.",
#                 "results": results,
#             }

#         # STEP 6: VERIFY EXAM STATUS
#         verification = exam_status(
#             token,
#             user_id,
#             schedule_exam_id,
#         )

#         results["verification"] = verification

#         if verification.get("status") == "pending":
#             return {
#                 "success": False,
#                 "stage": "verification",
#                 "message": "Exam status verification is pending.",
#                 "results": results,
#             }

#         return {
#             "success": True,
#             "stage": "completed",
#             "message": "Phase 1 completed successfully.",
#             "results": results,
#         }

#     except Exception as e:
#         return {
#             "success": False,
#             "stage": "error",
#             "message": str(e),
#             "results": results,
#         }


def run_phase_one(
    token,
    user_id,
    student_id,
    schedule_exam_id,
    session_id,
    reference_photo_url,
    exam_start_image_path,
    location=None,
):
    """
    Complete Phase 1 execution.

    1. Create Exam Status
    2. Upload Exam Start Selfie
    3. Update Student Exam Image
    4. Upload Same Image Again
    5. Perform Face Analysis
    6. Update Student Exam Image Again
    7. Verify Exam Status
    """

    results = {}

    try:
        location = location or {}

        # STEP 1: CREATE EXAM STATUS
        create_result = create_exam_status(
            token,
            user_id,
            schedule_exam_id,
            session_id,
        )

        results["create_exam_status"] = create_result

        if create_result.get("status") != "success":
            return {
                "success": False,
                "stage": "create_exam_status",
                "message": "Could not create exam status.",
                "results": results,
            }
        print("CREATE EXAM STATUS RESPONSE:", create_result)

        # Convert image once and reuse it
        image_data = image_to_data_url(exam_start_image_path)

        # STEP 2: FIRST IMAGE UPLOAD
        upload_result = upload_start_selfie(
            image_data,
            token,
            user_id,
        )

        results["image_upload"] = upload_result

        image_url = upload_result.get("url")

        if not image_url and isinstance(
            upload_result.get("data"), dict
        ):
            image_url = upload_result["data"].get("url")

        if not image_url:
            return {
                "success": False,
                "stage": "image_upload",
                "message": "First image URL was not returned.",
                "results": results,
            }

        # STEP 3: FIRST IMAGE REGISTRATION
        update_result = update_exam_start_image(
            token,
            user_id,
            schedule_exam_id,
            image_url,
            location.get("latitude"),
            location.get("longitude"),
            location.get("location_accuracy"),
            location.get("location"),
        )

        results["first_image_update"] = update_result

        if update_result.get("status") != "success":
            return {
                "success": False,
                "stage": "first_image_update",
                "message": "Could not register first exam image.",
                "results": results,
            }

        # STEP 4: UPLOAD SAME IMAGE AGAIN
        second_upload_result = upload_start_selfie(
            image_data,
            token,
            user_id,
        )

        results["second_image_upload"] = second_upload_result

        second_image_url = second_upload_result.get("url")

        if not second_image_url and isinstance(
            second_upload_result.get("data"), dict
        ):
            second_image_url = second_upload_result["data"].get("url")

        if not second_image_url:
            return {
                "success": False,
                "stage": "second_image_upload",
                "message": "Second image URL was not returned.",
                "results": results,
            }

        # STEP 5: FACE ANALYSIS USING SAME IMAGE
        analysis = analyze_face(
            image_path=exam_start_image_path,
            reference_photo_url=reference_photo_url,
            student_id=student_id,
            session_id=session_id,
        )

        results["face_analysis"] = analysis

        if not analysis.get("face_detected"):
            return {
                "success": False,
                "stage": "face_analysis",
                "message": "No face detected.",
                "results": results,
            }

        if not analysis.get("face_match"):
            return {
                "success": False,
                "stage": "face_analysis",
                "message": "Student face does not match.",
                "results": results,
            }

        # STEP 6: SECOND IMAGE REGISTRATION
        second_update_result = update_exam_start_image(
            token,
            user_id,
            schedule_exam_id,
            second_image_url,
            location.get("latitude"),
            location.get("longitude"),
            location.get("location_accuracy"),
            location.get("location"),
        )

        results["second_image_update"] = second_update_result

        if second_update_result.get("status") != "success":
            return {
                "success": False,
                "stage": "second_image_update",
                "message": "Could not register second exam image.",
                "results": results,
            }

        # STEP 7: FINAL EXAM STATUS VERIFICATION
        verification = exam_status(
            token,
            user_id,
            schedule_exam_id,
            session_id,
        )

        results["verification"] = verification

        if verification.get("status") == "pending":
            return {
                "success": False,
                "stage": "verification",
                "message": "Exam status verification is pending.",
                "results": results,
            }

        return {
            "success": True,
            "stage": "completed",
            "message": "Phase 1 completed successfully.",
            "results": results,
        }

    except Exception as e:
        return {
            "success": False,
            "stage": "error",
            "message": str(e),
            "results": results,
        }
