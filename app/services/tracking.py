import asyncio
from datetime import datetime, timezone

from app.moodle_client import call_moodle_function
from app.schemas.tracking import (
    Activity,
    CourseTracking,
    StudentTracking,
    from_moodle_ts,
)


# ---------- Busca de dados no Moodle ----------

async def _get_students(course_id: int) -> list[dict]:
    users = await call_moodle_function(
        "core_enrol_get_enrolled_users", courseid=course_id
    )
    # Ignora professores/admin: só quem tem o papel "student".
    return [
        u for u in users
        if any(r.get("shortname") == "student" for r in u.get("roles", []))
    ]


async def _get_assignments(course_id: int) -> list[dict]:
    data = await call_moodle_function(
        "mod_assign_get_assignments", **{"courseids[0]": course_id}
    )
    courses = data.get("courses", [])
    return courses[0].get("assignments", []) if courses else []


async def _get_quizzes(course_id: int) -> list[dict]:
    data = await call_moodle_function(
        "mod_quiz_get_quizzes_by_courses", **{"courseids[0]": course_id}
    )
    return data.get("quizzes", [])


async def _get_submissions(assignment_ids: list[int]) -> dict[tuple[int, int], dict]:
    """Devolve {(assignment_id, user_id): entrega}."""
    if not assignment_ids:
        return {}
    params = {f"assignmentids[{i}]": a_id for i, a_id in enumerate(assignment_ids)}
    data = await call_moodle_function("mod_assign_get_submissions", **params)
    result = {}
    for item in data.get("assignments", []):
        for sub in item.get("submissions", []):
            result[(item["assignmentid"], sub["userid"])] = sub
    return result


async def _get_attempts(quiz_id: int, user_id: int) -> list[dict]:
    data = await call_moodle_function(
        "mod_quiz_get_user_attempts", quizid=quiz_id, userid=user_id, status="all"
    )
    return data.get("attempts", [])


# ---------- Regras de status ----------

def _assign_activity(assignment: dict, submission: dict | None, now: datetime) -> Activity:
    due = from_moodle_ts(assignment.get("duedate"))
    submitted_at = None

    if submission and submission.get("status") == "submitted":
        submitted_at = from_moodle_ts(submission.get("timemodified"))
        status = "late" if due and submitted_at and submitted_at > due else "submitted"
    elif due and now > due:
        status = "missing"
    else:
        status = "pending"

    return Activity(
        cmid=assignment["cmid"],
        type="assign",
        name=assignment["name"],
        due_date=due,
        status=status,
        submitted_at=submitted_at,
    )


def _quiz_activity(quiz: dict, attempts: list[dict], now: datetime) -> Activity:
    due = from_moodle_ts(quiz.get("timeclose"))
    submitted_at = None
    finished = [a for a in attempts if a.get("state") == "finished"]

    if finished:
        submitted_at = from_moodle_ts(max(a.get("timefinish", 0) for a in finished))
        status = "late" if due and submitted_at and submitted_at > due else "submitted"
    elif any(a.get("state") in ("inprogress", "overdue") for a in attempts):
        status = "in_progress"
    elif due and now > due:
        status = "missing"
    else:
        status = "pending"

    return Activity(
        cmid=quiz["coursemodule"],
        type="quiz",
        name=quiz["name"],
        due_date=due,
        status=status,
        submitted_at=submitted_at,
    )


# ---------- Função principal ----------

async def build_course_tracking(
    course_id: int, now: datetime | None = None
) -> CourseTracking:
    now = now or datetime.now(timezone.utc)

    students, assignments, quizzes = await asyncio.gather(
        _get_students(course_id),
        _get_assignments(course_id),
        _get_quizzes(course_id),
    )

    submissions = await _get_submissions([a["id"] for a in assignments])

    pairs = [(q["id"], s["id"]) for q in quizzes for s in students]
    attempts_list = await asyncio.gather(*(_get_attempts(q, u) for q, u in pairs))
    attempts = dict(zip(pairs, attempts_list))

    result = []
    for student in students:
        activities = [
            _assign_activity(a, submissions.get((a["id"], student["id"])), now)
            for a in assignments
        ] + [
            _quiz_activity(q, attempts.get((q["id"], student["id"]), []), now)
            for q in quizzes
        ]
        result.append(
            StudentTracking(
                user_id=student["id"],
                fullname=student["fullname"],
                last_access=from_moodle_ts(student.get("lastaccess")),
                activities=activities,
            )
        )

    return CourseTracking(course_id=course_id, students=result)