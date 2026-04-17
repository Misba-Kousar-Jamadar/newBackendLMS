from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ...core.database import get_db
from ...utils.http_return_helper import returnException, returnSuccess

router = APIRouter(tags=["Manage Quiz"])


# Carries option data for quiz questions.
class QuizQuestionOptionItem(BaseModel):
    option_value: Optional[str] = None
    is_answer: int = 0
    explanation: Optional[str] = None


# Carries payload for creating a quiz.
class QuizCreateRequest(BaseModel):
    quiz_title: str = Field(..., min_length=1)
    quiz_instruction: Optional[str] = None
    quiz_description: Optional[str] = None
    academic_batch_id: Optional[int] = None
    semester_id: Optional[int] = None
    crs_id: Optional[int] = None
    quiz_date: Optional[str] = None
    quiz_time: Optional[str] = None
    start_date: Optional[str] = None
    start_time: Optional[str] = None
    end_date: Optional[str] = None
    end_time: Optional[str] = None
    duration: Optional[str] = None
    file_name: Optional[str] = None
    file_path: Optional[str] = None
    marks_flag: int = 0
    co_map_flag: int = 0
    bl_map_flag: int = 0
    practice_quiz: int = 0
    shuffle_questions: int = 0
    shuffle_options: int = 0
    answer_key_share_flag: int = 0
    status: int = 1
    created_by: int
    section_ids: list[int] = Field(default_factory=list)
    topic_ids: list[int] = Field(default_factory=list)


# Carries payload for updating an existing quiz.
class QuizUpdateRequest(BaseModel):
    quiz_title: Optional[str] = None
    quiz_instruction: Optional[str] = None
    quiz_description: Optional[str] = None
    academic_batch_id: Optional[int] = None
    semester_id: Optional[int] = None
    crs_id: Optional[int] = None
    quiz_date: Optional[str] = None
    quiz_time: Optional[str] = None
    start_date: Optional[str] = None
    start_time: Optional[str] = None
    end_date: Optional[str] = None
    end_time: Optional[str] = None
    duration: Optional[str] = None
    file_name: Optional[str] = None
    file_path: Optional[str] = None
    marks_flag: Optional[int] = None
    co_map_flag: Optional[int] = None
    bl_map_flag: Optional[int] = None
    practice_quiz: Optional[int] = None
    shuffle_questions: Optional[int] = None
    shuffle_options: Optional[int] = None
    answer_key_share_flag: Optional[int] = None
    status: Optional[int] = None
    modified_by: int
    section_ids: Optional[list[int]] = None
    topic_ids: Optional[list[int]] = None


# Carries payload for creating a quiz question.
class QuizQuestionCreateRequest(BaseModel):
    main_que_code: Optional[str] = None
    sub_que_code: Optional[str] = None
    question: str = Field(..., min_length=1)
    question_type: int
    marks: Optional[int] = None
    created_by: int
    options: list[QuizQuestionOptionItem] = Field(default_factory=list)
    clo_ids: list[int] = Field(default_factory=list)
    bloom_ids: list[int] = Field(default_factory=list)


# Carries payload for updating a quiz question.
class QuizQuestionUpdateRequest(BaseModel):
    main_que_code: Optional[str] = None
    sub_que_code: Optional[str] = None
    question: Optional[str] = None
    question_type: Optional[int] = None
    marks: Optional[int] = None
    modified_by: int
    options: Optional[list[QuizQuestionOptionItem]] = None
    clo_ids: Optional[list[int]] = None
    bloom_ids: Optional[list[int]] = None


# Carries payload for sharing a quiz with students.
class QuizShareRequest(BaseModel):
    created_by: int
    ssd_ids: Optional[list[int]] = None


# Returns available columns for a given table.
def _get_table_columns(db: Session, table_name: str) -> set[str]:
    rows = db.execute(
        text(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = DATABASE() AND table_name = :table_name
            """
        ),
        {"table_name": table_name},
    ).fetchall()
    return {row[0] for row in rows}


# Checks if a database routine exists in the active schema.
def _routine_exists(db: Session, routine_name: str) -> bool:
    exists = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM information_schema.routines
            WHERE routine_schema = DATABASE() AND routine_name = :routine_name
            """
        ),
        {"routine_name": routine_name},
    ).scalar()
    return bool(exists)


# Selects the first matching value from a row using fallback column names.
def _pick_value(row: dict[str, Any], candidates: list[str]) -> Any:
    for key in candidates:
        if key in row and row[key] is not None:
            return row[key]
    return None


# Builds an insert query using only columns that exist in the target table.
def _dynamic_insert(db: Session, table_name: str, payload: dict[str, Any]) -> int:
    columns = _get_table_columns(db, table_name)
    data = {key: value for key, value in payload.items() if key in columns and value is not None}
    if not data:
        raise ValueError(f"No matching insert columns found for {table_name}")

    sql = f"INSERT INTO {table_name} ({', '.join(data.keys())}) VALUES ({', '.join(f':{key}' for key in data.keys())})"
    result = db.execute(text(sql), data)
    return int(result.lastrowid or 0)


# Builds an update query using only columns that exist in the target table.
def _dynamic_update(db: Session, table_name: str, key_column: str, key_value: int, payload: dict[str, Any]) -> None:
    columns = _get_table_columns(db, table_name)
    data = {key: value for key, value in payload.items() if key in columns and value is not None}
    if not data:
        return

    set_clause = ", ".join(f"{key} = :{key}" for key in data.keys())
    data[key_column] = key_value
    db.execute(text(f"UPDATE {table_name} SET {set_clause} WHERE {key_column} = :{key_column}"), data)


# Checks whether a quiz has any start log entries.
def _quiz_has_started(db: Session, quiz_id: int) -> bool:
    return bool(
        db.execute(
            text("SELECT COUNT(*) FROM lms_quiz_start_log WHERE quiz_id = :quiz_id"),
            {"quiz_id": quiz_id},
        ).scalar()
        or 0
    )


# Fetches section mapping ids for a quiz.
def _fetch_quiz_section_ids(db: Session, quiz_id: int) -> list[int]:
    rows = db.execute(
        text("SELECT * FROM lms_quiz_section_mapping WHERE quiz_id = :quiz_id"),
        {"quiz_id": quiz_id},
    ).mappings().all()
    result = []
    for row in rows:
        section_id = _pick_value(dict(row), ["section_id", "sec_id", "id"])
        if section_id is not None:
            result.append(int(section_id))
    return result


# Fetches topic mapping ids for a quiz.
def _fetch_quiz_topic_ids(db: Session, quiz_id: int) -> list[int]:
    rows = db.execute(
        text("SELECT * FROM lms_quiz_topic_mapping WHERE quiz_id = :quiz_id"),
        {"quiz_id": quiz_id},
    ).mappings().all()
    result = []
    for row in rows:
        topic_id = _pick_value(dict(row), ["topic_id"])
        if topic_id is not None:
            result.append(int(topic_id))
    return result


def _fetch_quiz_students(db, quiz_id):
    try:
        rows = db.execute(
            text("""
                SELECT s.student_id, s.usno AS student_usn, s.name
                FROM lms_quiz_student_mapping qsm
                JOIN iems_students s ON s.usno = qsm.student_usn
                WHERE qsm.quiz_id = :quiz_id
            """),
            {"quiz_id": quiz_id}
        ).mappings().all()

        return [dict(row) for row in rows]

    except Exception as e:
        print("🔥 ERROR IN _fetch_quiz_students:", str(e))
        return []
    
    # Fetches options for a quiz question with function fallback support.
def _fetch_question_options(db: Session, quiz_id: int, qq_id: int) -> list[dict[str, Any]]:
    if _routine_exists(db, "lms_fetch_quiz_que_options_explanations"):
        rows = db.execute(
            text("SELECT * FROM lms_fetch_quiz_que_options_explanations(:quiz_id, :qq_id)"),
            {"quiz_id": quiz_id, "qq_id": qq_id},
        ).mappings().all()
        return [dict(row) for row in rows]

    rows = db.execute(
        text("SELECT * FROM lms_quiz_que_options WHERE quiz_id = :quiz_id AND qq_id = :qq_id ORDER BY qq_option_id ASC"),
        {"quiz_id": quiz_id, "qq_id": qq_id},
    ).mappings().all()
    return [dict(row) for row in rows]


# Fetches CLO mapping ids for a quiz question with function fallback support.
def _fetch_question_clo_ids(db: Session, quiz_id: int, qq_id: int) -> list[int]:
    if _routine_exists(db, "lms_fetch_quiz_que_clo_map_ids"):
        rows = db.execute(
            text("SELECT * FROM lms_fetch_quiz_que_clo_map_ids(:quiz_id, :qq_id)"),
            {"quiz_id": quiz_id, "qq_id": qq_id},
        ).fetchall()
        return [int(row[0]) for row in rows]

    rows = db.execute(
        text("SELECT clo_id FROM lms_quiz_que_clo_mapping WHERE quiz_id = :quiz_id AND qq_id = :qq_id"),
        {"quiz_id": quiz_id, "qq_id": qq_id},
    ).fetchall()
    return [int(row[0]) for row in rows]


# Fetches bloom mapping ids for a quiz question with function fallback support.
def _fetch_question_bloom_ids(db: Session, quiz_id: int, qq_id: int) -> list[int]:
    if _routine_exists(db, "lms_fetch_quiz_que_bloom_map_ids"):
        rows = db.execute(
            text("SELECT * FROM lms_fetch_quiz_que_bloom_map_ids(:quiz_id, :qq_id)"),
            {"quiz_id": quiz_id, "qq_id": qq_id},
        ).fetchall()
        return [int(row[0]) for row in rows]

    rows = db.execute(
        text("SELECT bloom_id FROM lms_quiz_que_bloom_mapping WHERE quiz_id = :quiz_id AND qq_id = :qq_id"),
        {"quiz_id": quiz_id, "qq_id": qq_id},
    ).fetchall()
    return [int(row[0]) for row in rows]


# Fetches all questions for a quiz with nested option and mapping details.
def _fetch_quiz_questions(db: Session, quiz_id: int) -> list[dict[str, Any]]:
    rows = db.execute(
        text("SELECT * FROM lms_quiz_questions WHERE quiz_id = :quiz_id ORDER BY qq_id ASC"),
        {"quiz_id": quiz_id},
    ).mappings().all()
    questions = []
    for row in rows:
        item = dict(row)
        qq_id = int(item["qq_id"])
        item["options"] = _fetch_question_options(db, quiz_id, qq_id)
        item["clo_ids"] = _fetch_question_clo_ids(db, quiz_id, qq_id)
        item["bloom_ids"] = _fetch_question_bloom_ids(db, quiz_id, qq_id)
        questions.append(item)
    return questions


# Fetches academic batch values for the manage quiz curriculum dropdown.
@router.get("/meta/curriculums")
def get_quiz_curriculums(db: Session = Depends(get_db)):
    rows = db.execute(
        text(
            """
            SELECT academic_batch_id, academic_batch_code, academic_batch_desc, academic_year, regulation_year
            FROM iems_academic_batch
ORDER BY academic_batch_id DESC
            """
        )
    ).mappings().all()
    return returnSuccess(rows)


# Fetches term values for the selected academic batch.
@router.get("/meta/terms")
def get_quiz_terms(academic_batch_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    query = """
        SELECT semester_id, semester, semester_desc, academic_batch_id
        FROM iems_semester
        WHERE 1=1
    """
    params: dict[str, Any] = {}
    if academic_batch_id is not None:
        query += " AND academic_batch_id = :academic_batch_id"
        params["academic_batch_id"] = academic_batch_id
    query += " ORDER BY semester_id DESC"
    rows = db.execute(text(query), params).mappings().all()
    return returnSuccess(rows)


# Fetches course values for the selected batch and term.
@router.get("/meta/courses")
def get_quiz_courses(
    academic_batch_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = """
        SELECT crs_id, crs_code, crs_title, academic_batch_id, semester
        FROM iems_courses
        WHERE 1=1
    """
    params: dict[str, Any] = {}
    if academic_batch_id is not None:
        query += " AND academic_batch_id = :academic_batch_id"
        params["academic_batch_id"] = academic_batch_id
    if semester_id is not None:
        query += " AND semester = (SELECT semester FROM iems_semester WHERE semester_id = :semester_id)"
        params["semester_id"] = semester_id
    query += " ORDER BY crs_id DESC"
    rows = db.execute(text(query), params).mappings().all()
    return returnSuccess(rows)


# Fetches section values for the selected batch and term.
@router.get("/meta/sections")
def get_quiz_sections(
    academic_batch_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = """
        SELECT id AS section_id, section, academic_batch_id, semester_id
        FROM iems_section
        WHERE 1=1
    """
    params: dict[str, Any] = {}
    if academic_batch_id is not None:
        query += " AND academic_batch_id = :academic_batch_id"
        params["academic_batch_id"] = academic_batch_id
    if semester_id is not None:
        query += " AND semester_id = :semester_id"
        params["semester_id"] = semester_id
    query += " ORDER BY id DESC"
    rows = db.execute(text(query), params).mappings().all()
    return returnSuccess(rows)


# Fetches topic values for the selected course context.
@router.get("/meta/topics")
def get_quiz_topics(academic_batch_id: int, semester_id: int, crs_id: int, db: Session = Depends(get_db)):
    rows = db.execute(
        text(
            """
            SELECT topic_id, topic_code, topic_title, course_id, semester_id, academic_batch_id
            FROM cudos_topic
            WHERE academic_batch_id = :academic_batch_id
              AND semester_id = :semester_id
              AND course_id = :crs_id
            ORDER BY topic_id DESC
            """
        ),
        {"academic_batch_id": academic_batch_id, "semester_id": semester_id, "crs_id": crs_id},
    ).mappings().all()
    return returnSuccess(rows)


# Fetches CLO values for the selected course.
@router.get("/meta/clo")
def get_quiz_clo(crs_id: int, db: Session = Depends(get_db)):
    rows = db.execute(
        text(
            """
            SELECT clo_id, clo_statement, clo_code, crs_id
            FROM cudos_clo
            WHERE crs_id = :crs_id
            ORDER BY clo_id ASC
            """
        ),
        {"crs_id": crs_id},
    ).mappings().all()
    return returnSuccess(rows)


# Fetches bloom level values for quiz question mapping.
@router.get("/meta/bloom-levels")
def get_quiz_bloom_levels(db: Session = Depends(get_db)):
    rows = db.execute(
        text(
            """
            SELECT bloom_id, level, learning, description
            FROM cudos_bloom_level
            ORDER BY bloom_id ASC
            """
        )
    ).mappings().all()
    return returnSuccess(rows)


# Creates a quiz and stores its section and topic mappings.
@router.post("/create")
def create_quiz(payload: QuizCreateRequest, db: Session = Depends(get_db)):
    if not payload.quiz_title.strip():
        return returnException("quiz_title is required")

    try:
        # Inserts quiz header values into the LMS quiz master table.
        quiz_id = _dynamic_insert(
            db,
            "lms_manage_quiz",
            {
                "quiz_title": payload.quiz_title.strip(),
                "quiz_instruction": payload.quiz_instruction,
                "quiz_description": payload.quiz_description,
                "academic_batch_id": payload.academic_batch_id,
                "semester_id": payload.semester_id,
                "crs_id": payload.crs_id,
                "quiz_date": payload.quiz_date,
                "quiz_time": payload.quiz_time,
                "start_date": payload.start_date,
                "start_time": payload.start_time,
                "end_date": payload.end_date,
                "end_time": payload.end_time,
                "duration": payload.duration,
                "file_name": payload.file_name,
                "file_path": payload.file_path,
                "marks_flag": payload.marks_flag,
                "co_map_flag": payload.co_map_flag,
                "bl_map_flag": payload.bl_map_flag,
                "practice_quiz": payload.practice_quiz,
                "shuffle_questions": payload.shuffle_questions,
                "shuffle_options": payload.shuffle_options,
                "answer_key_share_flag": payload.answer_key_share_flag,
                "status": payload.status,
                "created_by": payload.created_by,
                "created_date": datetime.now(),
            },
        )

        # Saves section mappings for the newly created quiz.
        for section_id in payload.section_ids:
            _dynamic_insert(
                db,
                "lms_quiz_section_mapping",
                {
                    "quiz_id": quiz_id,
                    "section_id": section_id,
                    "created_by": payload.created_by,
                    "created_date": datetime.now(),
                },
            )

        # Saves topic mappings for the newly created quiz.
        for topic_id in payload.topic_ids:
            _dynamic_insert(
                db,
                "lms_quiz_topic_mapping",
                {
                    "quiz_id": quiz_id,
                    "topic_id": topic_id,
                    "created_by": payload.created_by,
                    "created_date": datetime.now(),
                },
            )

        db.commit()
        return returnSuccess(
            {
                "quiz_id": quiz_id,
                "section_count": len(payload.section_ids),
                "topic_count": len(payload.topic_ids),
            },
            "Quiz created successfully",
        )
    except Exception as exc:
        db.rollback()
        return returnException(f"Failed to create quiz: {str(exc)}")


# Fetches paginated quiz list with start and share summary values.
@router.get("/list")
def get_quiz_list(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    academic_batch_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    crs_id: Optional[int] = Query(default=None),
    created_by: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    base_filter = "WHERE 1=1"
    params: dict[str, Any] = {}
    
    if academic_batch_id is not None:
        base_filter += " AND q.academic_batch_id = :academic_batch_id"
        params["academic_batch_id"] = academic_batch_id
    if semester_id is not None:
        base_filter += " AND q.semester_id = :semester_id"
        params["semester_id"] = semester_id
    if crs_id is not None:
        base_filter += " AND q.crs_id = :crs_id"
        params["crs_id"] = crs_id
    if created_by is not None:
        base_filter += " AND q.created_by = :created_by"
        params["created_by"] = created_by

    total = db.execute(
        text(f"SELECT COUNT(*) FROM lms_manage_quiz q {base_filter}"),
        params,
    ).scalar() or 0

    offset = (page - 1) * page_size
    rows = db.execute(
    text(
        f"""
        SELECT
            q.*,
            COALESCE(SUM(qq.marks), 0) AS total_marks,
            GROUP_CONCAT(DISTINCT s.section SEPARATOR ', ') AS section_names,
            GROUP_CONCAT(DISTINCT ct.topic_title SEPARATOR ', ') AS topic_names,
            (SELECT COUNT(*) FROM lms_quiz_questions qq WHERE qq.quiz_id = q.quiz_id) AS question_count,
            (SELECT COUNT(*) FROM lms_quiz_student_mapping qs WHERE qs.quiz_id = q.quiz_id) AS student_count,
            (SELECT COUNT(*) FROM lms_quiz_start_log ql WHERE ql.quiz_id = q.quiz_id) AS started_count,
            (SELECT COUNT(*) FROM lms_quiz_student_answer qa WHERE qa.quiz_id = q.quiz_id) AS answer_count
        FROM lms_manage_quiz q
        LEFT JOIN lms_quiz_section_mapping qsm ON q.quiz_id = qsm.quiz_id
        LEFT JOIN iems_section s ON qsm.section_id = s.id
        LEFT JOIN lms_quiz_topic_mapping qtm ON q.quiz_id = qtm.quiz_id
        LEFT JOIN cudos_topic ct ON qtm.topic_id = ct.topic_id
        LEFT JOIN lms_quiz_questions qq ON q.quiz_id = qq.quiz_id
        {base_filter}
        GROUP BY q.quiz_id
        ORDER BY q.quiz_id DESC
        LIMIT :limit OFFSET :offset
        """
    ),
    {**params, "limit": page_size, "offset": offset},
).mappings().all()
    return returnSuccess({
    "page": page,
    "page_size": page_size,
    "total": int(total),
    "items": [dict(r) for r in rows]
})


# Fetches quiz details with mappings, questions, and share summary.
@router.get("/{quiz_id}")
def get_quiz_details(quiz_id: int, db: Session = Depends(get_db)):
    quiz = db.execute(
        text("SELECT * FROM lms_manage_quiz WHERE quiz_id = :quiz_id"),
        {"quiz_id": quiz_id},
    ).mappings().first()
    if not quiz:
        return returnException("Quiz not found")

    students = _fetch_quiz_students(db, quiz_id)

    start_count = db.execute(
        text("SELECT COUNT(*) FROM lms_quiz_start_log WHERE quiz_id = :quiz_id"),
        {"quiz_id": quiz_id},
    ).scalar() or 0

    answers_count = db.execute(
        text("SELECT COUNT(*) FROM lms_quiz_student_answer WHERE quiz_id = :quiz_id"),
        {"quiz_id": quiz_id},
    ).scalar() or 0

    return returnSuccess(
        {
            "quiz": dict(quiz),
            "section_ids": _fetch_quiz_section_ids(db, quiz_id),
            "topic_ids": _fetch_quiz_topic_ids(db, quiz_id),
            "questions": _fetch_quiz_questions(db, quiz_id),
            "students": [dict(row) for row in students],
            "started_count": int(start_count),
            "answers_count": int(answers_count),
            "is_edit_blocked": bool(start_count),
        }
    )


# Updates quiz details and replaces its section and topic mappings.
@router.get("/{quiz_id}")
def get_quiz_details(quiz_id: int, db: Session = Depends(get_db)):
    try:
        quiz = db.execute(
            text("SELECT * FROM lms_manage_quiz WHERE quiz_id = :quiz_id"),
            {"quiz_id": quiz_id},
        ).mappings().first()

        if not quiz:
            return returnException("Quiz not found")

        # SAFE fetch (this was crashing before)
        try:
            questions = _fetch_quiz_questions(db, quiz_id)
        except Exception as e:
            print("🔥 ERROR IN FETCH QUESTIONS:", str(e))
            questions = []

        try:
            students = _fetch_quiz_students(db, quiz_id)
        except Exception as e:
            print("🔥 ERROR IN FETCH STUDENTS:", str(e))
            students = []

        start_count = db.execute(
            text("SELECT COUNT(*) FROM lms_quiz_start_log WHERE quiz_id = :quiz_id"),
            {"quiz_id": quiz_id},
        ).scalar() or 0

        answers_count = db.execute(
            text("SELECT COUNT(*) FROM lms_quiz_student_answer WHERE quiz_id = :quiz_id"),
            {"quiz_id": quiz_id},
        ).scalar() or 0

        return returnSuccess(
            {
                "quiz": dict(quiz),
                "section_ids": _fetch_quiz_section_ids(db, quiz_id),
                "topic_ids": _fetch_quiz_topic_ids(db, quiz_id),
                "questions": questions,
                "students": students,
                "started_count": int(start_count),
                "answers_count": int(answers_count),
                "is_edit_blocked": bool(start_count),
            }
        )

    except Exception as e:
        print("🔥 FULL ERROR:", str(e))
        return returnException(f"Server error: {str(e)}")
# Creates a question with options, CLO mappings, and bloom mappings.
@router.post("/{quiz_id}/question")
def create_quiz_question(quiz_id: int, payload: QuizQuestionCreateRequest, db: Session = Depends(get_db)):
    quiz_exists = db.execute(
        text("SELECT quiz_id FROM lms_manage_quiz WHERE quiz_id = :quiz_id"),
        {"quiz_id": quiz_id},
    ).scalar()
    if not quiz_exists:
        return returnException("Quiz not found")

    if _quiz_has_started(db, quiz_id):
        return returnException("Question create is blocked because the quiz has already started")

    try:
        # Inserts the main quiz question before saving child mappings.
        qq_id = _dynamic_insert(
            db,
            "lms_quiz_questions",
            {
                "quiz_id": quiz_id,
                "main_que_code": payload.main_que_code,
                "sub_que_code": payload.sub_que_code,
                "question": payload.question.strip(),
                "question_type": payload.question_type,
                "marks": payload.marks,
                "created_by": payload.created_by,
                "created_date": datetime.now(),
            },
        )

        # Saves option rows for the created quiz question.
        for option in payload.options:
            _dynamic_insert(
                db,
                "lms_quiz_que_options",
                {
                    "quiz_id": quiz_id,
                    "qq_id": qq_id,
                    "question_type": payload.question_type,
                    "option_value": option.option_value,
                    "is_answer": option.is_answer,
                    "option_explanation": option.explanation or "",
                    "created_by": payload.created_by,
                    "created_date": datetime.now(),
                },
            )

        # Saves CLO mappings for the created quiz question.
        for clo_id in payload.clo_ids:
            _dynamic_insert(
                db,
                "lms_quiz_que_clo_mapping",
                {
                    "quiz_id": quiz_id,
                    "qq_id": qq_id,
                    "clo_id": clo_id,
                    "created_by": payload.created_by,
                    "created_date": datetime.now(),
                },
            )

        # Saves bloom mappings for the created quiz question.
        for bloom_id in payload.bloom_ids:
            _dynamic_insert(
                db,
                "lms_quiz_que_bloom_mapping",
                {
                    "quiz_id": quiz_id,
                    "qq_id": qq_id,
                    "bloom_id": bloom_id,
                    "created_by": payload.created_by,
                    "created_date": datetime.now(),
                },
            )

        db.commit()
        return returnSuccess({"quiz_id": quiz_id, "qq_id": qq_id}, "Quiz question created successfully")
    except Exception as exc:
        db.rollback()
        return returnException(f"Failed to create quiz question: {str(exc)}")


# Updates a question and fully replaces its option and mapping rows.
@router.put("/question/{qq_id}")
def update_quiz_question(qq_id: int, payload: QuizQuestionUpdateRequest, db: Session = Depends(get_db)):
    row = db.execute(
        text("SELECT quiz_id FROM lms_quiz_questions WHERE qq_id = :qq_id"),
        {"qq_id": qq_id},
    ).mappings().first()
    if not row:
        return returnException("Quiz question not found")

    quiz_id = int(row["quiz_id"])
    if _quiz_has_started(db, quiz_id):
        return returnException("Question edit is blocked because the quiz has already started")

    try:
        # Updates the quiz question master row.
        _dynamic_update(
            db,
            "lms_quiz_questions",
            "qq_id",
            qq_id,
            {
                "main_que_code": payload.main_que_code,
                "sub_que_code": payload.sub_que_code,
                "question": payload.question.strip() if payload.question else None,
                "question_type": payload.question_type,
                "marks": payload.marks,
                "modified_by": payload.modified_by,
                "modified_date": datetime.now(),
            },
        )

        # Replaces question options when option values are supplied.
        if payload.options is not None:
            db.execute(text("DELETE FROM lms_quiz_que_options WHERE qq_id = :qq_id"), {"qq_id": qq_id})
            question_type = payload.question_type
            if question_type is None:
                current_type = db.execute(
                    text("SELECT question_type FROM lms_quiz_questions WHERE qq_id = :qq_id"),
                    {"qq_id": qq_id},
                ).scalar()
                question_type = int(current_type or 0)
            for option in payload.options:
               _dynamic_insert(
                   db,
                   "lms_quiz_que_options",
                  {
                       "quiz_id": quiz_id,
                       "qq_id": qq_id,
                       "question_type": payload.question_type,
                       "option_value": option.option_value,
                       "is_answer": option.is_answer,
                       "option_explanation": option.explanation or "",  # ✅ FIX
                       "created_by": payload.created_by,
                       "created_date": datetime.now(),
                  },
          )

        # Replaces CLO mappings when clo ids are supplied.
        if payload.clo_ids is not None:
            db.execute(text("DELETE FROM lms_quiz_que_clo_mapping WHERE qq_id = :qq_id"), {"qq_id": qq_id})
            for clo_id in payload.clo_ids:
                _dynamic_insert(
                    db,
                    "lms_quiz_que_clo_mapping",
                    {
                        "quiz_id": quiz_id,
                        "qq_id": qq_id,
                        "clo_id": clo_id,
                        "created_by": payload.modified_by,
                        "created_date": datetime.now(),
                    },
                )

        # Replaces bloom mappings when bloom ids are supplied.
        if payload.bloom_ids is not None:
            db.execute(text("DELETE FROM lms_quiz_que_bloom_mapping WHERE qq_id = :qq_id"), {"qq_id": qq_id})
            for bloom_id in payload.bloom_ids:
                _dynamic_insert(
                    db,
                    "lms_quiz_que_bloom_mapping",
                    {
                        "quiz_id": quiz_id,
                        "qq_id": qq_id,
                        "bloom_id": bloom_id,
                        "created_by": payload.modified_by,
                        "created_date": datetime.now(),
                    },
                )

        db.commit()
        return returnSuccess({"qq_id": qq_id}, "Quiz question updated successfully")
    except Exception as exc:
        db.rollback()
        return returnException(f"Failed to update quiz question: {str(exc)}")
@router.post("/add_question")
def add_question(payload: dict, db: Session = Depends(get_db)):
    try:
        db.execute(text("""
            INSERT INTO lms_quiz_questions 
            (quiz_id, question, option1, option2, option3, option4, correct_option, marks)
            VALUES 
            (:quiz_id, :question, :option1, :option2, :option3, :option4, :correct_option, :marks)
        """), payload)

        db.commit()

        return returnSuccess("Question added successfully")

    except Exception as e:
        return returnException(str(e))

@router.delete("/delete_quiz/{quiz_id}")
def delete_quiz(quiz_id: int, db: Session = Depends(get_db)):
    try:
        # 1. Check quiz exists
        quiz = db.execute(
            text("SELECT quiz_id FROM lms_manage_quiz WHERE quiz_id = :quiz_id"),
            {"quiz_id": quiz_id}
        ).scalar()

        if not quiz:
            return returnException("Quiz not found")

        # 2. Check if started
        started = db.execute(
            text("SELECT COUNT(*) FROM lms_quiz_start_log WHERE quiz_id = :quiz_id"),
            {"quiz_id": quiz_id}
        ).scalar() or 0

        if started:
            return returnException("Quiz already started, cannot delete")

        # 3. Delete child tables FIRST
        db.execute(text("DELETE FROM lms_quiz_student_mapping WHERE quiz_id = :quiz_id"), {"quiz_id": quiz_id})
        db.execute(text("DELETE FROM lms_quiz_section_mapping WHERE quiz_id = :quiz_id"), {"quiz_id": quiz_id})
        db.execute(text("DELETE FROM lms_quiz_topic_mapping WHERE quiz_id = :quiz_id"), {"quiz_id": quiz_id})
        db.execute(text("DELETE FROM lms_quiz_questions WHERE quiz_id = :quiz_id"), {"quiz_id": quiz_id})

        # 4. Delete main quiz
        db.execute(text("DELETE FROM lms_manage_quiz WHERE quiz_id = :quiz_id"), {"quiz_id": quiz_id})

        db.commit()

        return returnSuccess({"quiz_id": quiz_id}, "Quiz deleted successfully")

    except Exception as e:
        db.rollback()
        return returnException(str(e))
    
# Deletes a quiz question only when the quiz has not started.
@router.delete("/question/{qq_id}")
def delete_quiz_question(qq_id: int, db: Session = Depends(get_db)):
    row = db.execute(
        text("SELECT quiz_id FROM lms_quiz_questions WHERE qq_id = :qq_id"),
        {"qq_id": qq_id},
    ).mappings().first()
    if not row:
        return returnException("Quiz question not found")

    quiz_id = int(row["quiz_id"])
    if _quiz_has_started(db, quiz_id):
        return returnException("Question delete is blocked because the quiz has already started")

    try:
        # Deletes child option and mapping rows before removing the question.
        db.execute(text("DELETE FROM lms_quiz_que_options WHERE qq_id = :qq_id"), {"qq_id": qq_id})
        db.execute(text("DELETE FROM lms_quiz_que_clo_mapping WHERE qq_id = :qq_id"), {"qq_id": qq_id})
        db.execute(text("DELETE FROM lms_quiz_que_bloom_mapping WHERE qq_id = :qq_id"), {"qq_id": qq_id})
        db.execute(text("DELETE FROM lms_quiz_questions WHERE qq_id = :qq_id"), {"qq_id": qq_id})
        db.commit()
        return returnSuccess({"qq_id": qq_id}, "Quiz question deleted successfully")
    except Exception as exc:
        db.rollback()
        return returnException(f"Failed to delete quiz question: {str(exc)}")


# Shares a quiz with students fetched from the course-to-student mapping table.
@router.post("/{quiz_id}/share")
def share_quiz(quiz_id: int, payload: QuizShareRequest, db: Session = Depends(get_db)):
    quiz = db.execute(
        text("SELECT * FROM lms_manage_quiz WHERE quiz_id = :quiz_id"),
        {"quiz_id": quiz_id},
    ).mappings().first()
    if not quiz:
        return returnException("Quiz not found")

    if _quiz_has_started(db, quiz_id):
        return returnException("Quiz share is blocked because the quiz has already started")

    inserted = 0
    skipped = 0

    try:
        if payload.ssd_ids:
            # Share with specific students only
            for ssd_id in payload.ssd_ids:
                # Get student USN from iems_students
                student = db.execute(
                    text("SELECT student_id, usno FROM iems_students WHERE student_id = :ssd_id"),
                    {"ssd_id": ssd_id}
                ).mappings().first()
                if not student:
                    skipped += 1
                    continue

                existing = db.execute(
                    text("SELECT COUNT(*) FROM lms_quiz_student_mapping WHERE quiz_id = :quiz_id AND ssd_id = :ssd_id"),
                    {"quiz_id": quiz_id, "ssd_id": ssd_id},
                ).scalar() or 0
                if existing:
                    skipped += 1
                    continue

                _dynamic_insert(
                    db,
                    "lms_quiz_student_mapping",
                    {
                        "quiz_id": quiz_id,
                        "ssd_id": ssd_id,
                        "student_usn": student['usno'],
                        "created_by": payload.created_by,
                        "created_date": datetime.now(),
                    },
                )
                inserted += 1
        else:
            # Auto-map all course students (existing logic)
            mapping_columns = _get_table_columns(db, "cudos_map_courseto_student")
            query = "SELECT * FROM cudos_map_courseto_student WHERE 1=1"
            params: dict[str, Any] = {}

            crs_id = _pick_value(dict(quiz), ["crs_id", "course_id"])
            if crs_id is not None:
                if "crs_id" in mapping_columns:
                    query += " AND crs_id = :crs_id"
                    params["crs_id"] = crs_id
                elif "course_id" in mapping_columns:
                    query += " AND course_id = :crs_id"
                    params["crs_id"] = crs_id

            section_ids = _fetch_quiz_section_ids(db, quiz_id)
            if section_ids:
                if "section_id" in mapping_columns:
                    section_clause = ", ".join(str(section_id) for section_id in section_ids)
                    query += f" AND section_id IN ({section_clause})"
                elif "section" in mapping_columns:
                    sections = db.execute(
                        text("SELECT section FROM iems_section WHERE id IN :section_ids"),
                        {"section_ids": tuple(section_ids)},
                    ).fetchall()
                    values = [row[0] for row in sections if row[0] is not None]
                    if values:
                        joined = ", ".join(f"'{value}'" for value in values)
                        query += f" AND section IN ({joined})"

            rows = db.execute(text(query), params).mappings().all()

            for row in rows:
                data = dict(row)
                student_id = _pick_value(data, ["ssd_id", "student_id"])
                student_usn = _pick_value(data, ["student_usn", "usn"])
                if student_id is None:
                    skipped += 1
                    continue

                existing = db.execute(
                    text("SELECT COUNT(*) FROM lms_quiz_student_mapping WHERE quiz_id = :quiz_id AND ssd_id = :student_id"),
                    {"quiz_id": quiz_id, "student_id": student_id},
                ).scalar() or 0
                if existing:
                    skipped += 1
                    continue

                _dynamic_insert(
                    db,
                    "lms_quiz_student_mapping",
                    {
                        "quiz_id": quiz_id,
                        "ssd_id": student_id,
                        "student_usn": student_usn,
                        "created_by": payload.created_by,
                        "created_date": datetime.now(),
                    },
                )
                inserted += 1

        db.commit()
        return returnSuccess({
            "quiz_id": quiz_id, 
            "inserted": inserted, 
            "skipped": skipped, 
            "ssd_ids_provided": bool(payload.ssd_ids),
            "provided_count": len(payload.ssd_ids) if payload.ssd_ids else 0
        }, "Quiz shared successfully")
    except Exception as exc:
        db.rollback()
        return returnException(f"Failed to share quiz: {str(exc)}")


# Fetches student share details and secured marks for a quiz.
@router.get("/students/{quiz_id}")
def get_students(quiz_id: int, db: Session = Depends(get_db)):
    try:
        students = db.execute(text("""
            SELECT 
                student_id,
                usno AS usn,
                CONCAT(first_name, ' ', last_name) AS name
            FROM iems_students
        """)).mappings().all()

        return returnSuccess([dict(row) for row in students])

    except Exception as e:
        return returnException(str(e))

@router.post("/assign_students")
def assign_students(payload: dict, db: Session = Depends(get_db)):
    try:
        quiz_id = payload.get("quiz_id")
        students = payload.get("students", [])

        # delete old mapping
        db.execute(text("""
            DELETE FROM lms_quiz_student_mapping
            WHERE quiz_id = :quiz_id
        """), {"quiz_id": quiz_id})

        for student_id in students:
            student = db.execute(text("""
                SELECT student_id, usno
                FROM iems_students
                WHERE student_id = :id
            """), {"id": student_id}).mappings().first()

            if not student:
                continue

            db.execute(text("""
    INSERT INTO lms_quiz_student_mapping 
    (quiz_id, ssd_id, student_usn)
    VALUES (:quiz_id, :ssd_id, :usn)
"""), {
    "quiz_id": quiz_id,
    "ssd_id": student["student_id"],
    "usn": student["usno"]
})

        db.commit()
        return returnSuccess("Students assigned successfully")

    except Exception as e:
        db.rollback()
        return returnException(str(e))

@router.get("/{quiz_id}/assigned-students")
def get_assigned_students(quiz_id: int, db: Session = Depends(get_db)):
    try:
        rows = db.execute(text("""
            SELECT 
                s.student_id,
                s.usno AS usn,
                CONCAT(s.first_name, ' ', s.last_name) AS name
            FROM lms_quiz_student_mapping qsm
            JOIN iems_students s 
                ON s.usno = qsm.student_usn
            WHERE qsm.quiz_id = :quiz_id
        """), {"quiz_id": quiz_id}).mappings().all()

        return returnSuccess([dict(r) for r in rows])

    except Exception as e:
        return returnException(str(e))

@router.get("/{quiz_id}/course-students")
def get_quiz_course_students(quiz_id: int, db: Session = Depends(get_db)):
    """Get all course students for quiz sections (for sharing)"""
    # Get quiz sections first
    section_ids = _fetch_quiz_section_ids(db, quiz_id)
    if not section_ids:
        return returnSuccess({"quiz_id": quiz_id, "total": 0, "items": [], "message": "No sections mapped to quiz"})
    
    # Query students from course mapping for quiz sections
    rows = db.execute(
        text("""
            SELECT DISTINCT 
                cs.ssd_id,
                cs.student_usn as student_usn,
                CONCAT(s.first_name, ' ', COALESCE(s.middle_name, ''), ' ', s.last_name) as student_name,
                s.regno
            FROM cudos_map_courseto_student cs
            JOIN iems_students s ON cs.ssd_id = s.student_id
            WHERE cs.section_id IN :section_ids
            ORDER BY cs.student_usn
        """),
        {"section_ids": tuple(section_ids)}
    ).mappings().all()
    
    return returnSuccess({
        "quiz_id": quiz_id, 
        "total": len(rows), 
        "items": rows,
        "sections_count": len(section_ids)
    })

print("🔥 THIS API IS RUNNING")