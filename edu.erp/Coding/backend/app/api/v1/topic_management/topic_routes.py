from urllib import request

from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import distinct, text
from datetime import date, datetime
from typing import Optional

from app.core.database import get_db
from app.db.models import (
    IEMSCourses,
    IEMSection,
    CudosTopic,
    IEMSAcademicBatch,
    IEMSemester,
    LMSMapInstructorTopic,
    TopicLessonSchedule,
    LMSMapPortionLS,
    IEMSUsers,
    CudosMapCourseToCourseInstructor
)
from .topic_schema import (
    CourseListRequest,
    TopicListRequest,
    InstructorListRequest,
    TopicCreateRequest,
    UpdateInstructorRequest,
    AddNewTopicRequest,  # 🔥 NEW: For /add_new_topic validation
    UpdateScheduleRequest
)
from app.api.v1.ems_module.comman_functions.comman_function import (
    get_topics as comman_get_topics,
    map_lesson as comman_map_lesson,
)

router = APIRouter(tags=["Topic Management"])


def success_response(data, message="Success"):
    return {"status": True, "message": message, "data": data}


def error_response(message, data=None):
    return {"status": False, "message": message, "data": data}


# =========================================================
# DROPDOWN APIs
# =========================================================

@router.post("/curriculum_list")
def get_curriculum_list_post(db: Session = Depends(get_db)):
    try:
        data = db.query(IEMSAcademicBatch).all()
        result = [
            {"value": row.academic_batch_id, "label": f"{row.academic_batch_desc} ({row.academic_year})"}
            for row in data
        ]
        return success_response(result)
    except Exception as e:
        return error_response(str(e))


@router.post("/semester_list")
def get_semester_list_post(db: Session = Depends(get_db)):
    try:
        data = db.query(IEMSemester).all()
        result = [
            {"value": row.semester_id, "label": f"Semester {row.semester}" if row.semester else row.semester_desc}
            for row in data
        ]
        return success_response(result)
    except Exception as e:
        return error_response(str(e))


@router.post("/course_list")
def get_course_list(request: CourseListRequest, db: Session = Depends(get_db)):
    try:
        query = db.query(IEMSCourses)
        if request.curriculum_id:
            query = query.filter(IEMSCourses.academic_batch_id == request.curriculum_id)
        courses = query.all()
        result = [
            {
                "value": row.crs_id,
                "label": row.crs_title or f"Course {row.crs_id}",
                "crs_id": row.crs_id,
                "crs_code": row.crs_code,
                "crs_title": row.crs_title,
                "semester": row.semester,
            }
            for row in courses
        ]
        return success_response(result)
    except Exception as e:
        return error_response(str(e))


@router.post("/section_list_post")
def get_section_list(
    course_id: Optional[int] = Body(None),
    semester_id: Optional[int] = Body(None),
    academic_batch_id: Optional[int] = Body(None),
    db: Session = Depends(get_db)
):
    try:
        query = db.query(IEMSection)
        if academic_batch_id:
            query = query.filter(IEMSection.academic_batch_id == academic_batch_id)
        if semester_id:
            query = query.filter(IEMSection.semester_id == semester_id)
        sections = query.all()
        if sections:
            return [{"value": s.id, "label": s.section or f"Section {s.id}"} for s in sections]
        default_sections = ["A", "B", "C", "D"]
        result = []
        for section_name in default_sections:
            existing = db.query(IEMSection).filter(IEMSection.section == section_name).first()
            if existing:
                result.append({"value": existing.id, "label": existing.section})
            else:
                new_sec = IEMSection(
                    section=section_name,
                    academic_batch_id=academic_batch_id,
                    semester_id=semester_id,
                    status=1
                )
                db.add(new_sec)
                db.flush()
                result.append({"value": new_sec.id, "label": section_name})
        db.commit()
        return result
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# IMPORT TOPIC
# =========================================================

@router.post("/import_topic")
def import_topic(
    academic_batch_id: int = Body(...),
    semester_id: int = Body(...),
    course_id: int = Body(...),
    section_id: int = Body(...),
    created_by: int = Body(1),
    db: Session = Depends(get_db)
):
    try:
        master_topics = db.query(CudosTopic).filter(
            CudosTopic.semester_id == semester_id,
            CudosTopic.course_id == course_id
        ).all()

        if not master_topics:
            return {"status": "error", "message": "No topics found in master source (cudos_topic)"}

        imported_count = 0
        for topic in master_topics:
            exists = db.query(LMSMapInstructorTopic).filter(
                LMSMapInstructorTopic.topic_id == topic.topic_id,
                LMSMapInstructorTopic.crs_id == course_id,
                LMSMapInstructorTopic.section_id == section_id
            ).first()
            if not exists:
                new_mapping = LMSMapInstructorTopic(
                    academic_batch_id=academic_batch_id,
                    semester_id=semester_id,
                    crs_id=course_id,
                    section_id=section_id,
                    topic_id=topic.topic_id,
                    created_by=created_by
                )
                db.add(new_mapping)
                imported_count += 1

        db.commit()

        if imported_count == 0:
            return {"status": "success", "success": False, "message": "All topics already imported"}
        return {"status": "success", "success": True, "message": f"Successfully imported {imported_count} new topics"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

# =========================================================
# TOPIC LIST — always returns ALL topics from cudos_topic
# with instructor + delivery date from joined tables
# =========================================================

@router.post("/topic_list")
def topic_list(request: TopicListRequest, db: Session = Depends(get_db)):
    try:
        topics = db.query(CudosTopic).filter(
            CudosTopic.course_id == request.course_id,
            CudosTopic.semester_id == request.semester_id
        ).all()

        if not topics:
            return success_response([])

        # Get all mappings for this course/section in one query
        mappings = {}
        if request.section_id:
            imported_mappings = db.query(LMSMapInstructorTopic).filter(
                LMSMapInstructorTopic.crs_id == request.course_id,
                LMSMapInstructorTopic.semester_id == request.semester_id,
                LMSMapInstructorTopic.section_id == request.section_id
            ).all()
            mappings = {m.topic_id: m for m in imported_mappings}

        response = []
        for topic in topics:
            mapping = mappings.get(topic.topic_id)

            # ── Instructor name from lms_map_instructor_topic.instructor_id ──
            instructor_name = "Not Assigned"
            instructor_id   = None
            if mapping and mapping.instructor_id:
                instructor = db.query(IEMSUsers).filter(
                    IEMSUsers.id == mapping.instructor_id
                ).first()
                if instructor:
                    fn = getattr(instructor, "first_name", "") or ""
                    ln = getattr(instructor, "last_name",  "") or ""
                    full = f"{fn} {ln}".strip()
                    if full:
                        instructor_name = full
                        instructor_id   = mapping.instructor_id

            # ── Delivery date from cudos_topic.actual_delivery_date ──────────
            # (updated by update_topic endpoint)
            actual_delivery_date = None
            conduction_date      = None
            if topic.actual_delivery_date:
                actual_delivery_date = topic.actual_delivery_date.isoformat()
            if topic.conduction_date:
                conduction_date = topic.conduction_date.isoformat()

            # ── Lesson schedule (portion_refs) ───────────────────────────────
            portion_refs = []
            try:
                rows = db.execute(text("""
                    SELECT portion_ref FROM lms_map_portion_ls
                    WHERE topic_id = :tid AND portion_ref IS NOT NULL AND portion_ref != ''
                """), {"tid": topic.topic_id}).fetchall()
                portion_refs = [r[0] for r in rows if r[0]]
            except Exception:
                pass
            lesson_schedule = ", ".join(portion_refs) if portion_refs else None
            
            response.append({
                "topic_id":            topic.topic_id,
                "mapping_id":          mapping.inst_map_id if mapping else None,
                "inst_map_id":         mapping.inst_map_id if mapping else None,
                "topic_code":          topic.topic_code,
                "topic_title":         topic.topic_title,
                "topic_content":       topic.topic_content,
                "topic_hrs":           topic.topic_hrs,
                "num_of_sessions":     topic.num_of_sessions,
                "section_id":          request.section_id,
                "instructor_id":       instructor_id,
                "instructor_name":     instructor_name,
                "lesson_schedule":     lesson_schedule,
                "portion_to_be_covered": portion_refs[0] if portion_refs else "",
                "conduction_date":     conduction_date,
                "actual_delivery_date":actual_delivery_date,
                "marks_expt":          topic.marks_expt,
                "is_imported":         mapping is not None,
            })

        return success_response(response)
    except Exception as e:
        print(f"ERROR in topic_list: {e}")
        return error_response(str(e))


# =========================================================
# UPDATE TOPIC — saves title, conduction_date, actual_delivery_date to cudos_topic
# =========================================================

@router.put("/update_topic/{topic_id}")
def update_topic(topic_id: int, request: TopicCreateRequest, db: Session = Depends(get_db)):
    topic = db.query(CudosTopic).filter(CudosTopic.topic_id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    try:
        topic.topic_code    = request.topic_code
        topic.topic_title   = request.topic_title
        topic.topic_content = request.topic_content
        topic.academic_batch_id = request.academic_batch_id
        topic.semester_id   = request.semester_id
        topic.course_id     = request.course_id
        topic.modified_by   = request.created_by
        topic.modified_date = date.today()
        # Save conduction_date / actual_delivery_date if provided
        if hasattr(request, "conduction_date") and request.conduction_date:
            topic.conduction_date = request.conduction_date
        if hasattr(request, "actual_delivery_date") and request.actual_delivery_date:
            topic.actual_delivery_date = request.actual_delivery_date
        db.commit()
        db.refresh(topic)
        return {"message": "Topic updated successfully"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# DELETE TOPIC
# =========================================================

@router.delete("/delete_topic/{topic_id}")
def delete_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = db.query(CudosTopic).filter(CudosTopic.topic_id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    try:
        db.delete(topic)
        db.commit()
        return {"message": "Topic deleted successfully"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# INSTRUCTOR LIST
# =========================================================

@router.post("/instructor_list")
def instructor_list(
    request: InstructorListRequest,
    db: Session = Depends(get_db)
):
    try:
        # Fetch users as instructors directly from IEMSUsers to populate dropdown
        instructors = db.query(IEMSUsers).all()

        return success_response([
            {
                "value": inst.id,
                "label": f"{inst.first_name or ''} {inst.last_name or ''}".strip()
            }
            for inst in instructors
            if (inst.first_name or inst.last_name)
        ])

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
# =========================================================
# UPDATE INSTRUCTOR — saves instructor_id to lms_map_instructor_topic
# =========================================================

@router.put("/update_instructor/{mapping_id}")
def update_instructor(
    mapping_id: int,
    request: UpdateInstructorRequest,
    db: Session = Depends(get_db)
):
    mapping = db.query(LMSMapInstructorTopic).filter(
        LMSMapInstructorTopic.inst_map_id == mapping_id
    ).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="Mapping not found")
    mapping.instructor_id = request.course_instructor_id
    db.commit()
    db.refresh(mapping)
    return {"status": True, "message": "Instructor updated successfully"}


# =========================================================
# UPDATE MAPPING — saves instructor_id + optional delivery dates
# Used by EditTopicPage when saving changes
# =========================================================

@router.put("/update_mapping/{mapping_id}")
def update_mapping(
    mapping_id: int,
    instructor_id: Optional[int] = Body(None),
    conduction_date: Optional[str] = Body(None),
    actual_delivery_date: Optional[str] = Body(None),
    db: Session = Depends(get_db)
):
    mapping = db.query(LMSMapInstructorTopic).filter(
        LMSMapInstructorTopic.inst_map_id == mapping_id
    ).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="Mapping not found")
    try:
        if instructor_id is not None:
            mapping.instructor_id = instructor_id
        db.commit()
        db.refresh(mapping)

        # Also persist delivery dates to cudos_topic
        if (conduction_date or actual_delivery_date):
            topic = db.query(CudosTopic).filter(
                CudosTopic.topic_id == mapping.topic_id
            ).first()
            if topic:
                if conduction_date:
                    topic.conduction_date = datetime.strptime(conduction_date, "%Y-%m-%d").date()
                if actual_delivery_date:
                    topic.actual_delivery_date = datetime.strptime(actual_delivery_date, "%Y-%m-%d").date()
                db.commit()

        return {"status": True, "message": "Mapping updated successfully"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# CUDOS TOPICS (not yet imported for this section)
# =========================================================

@router.post("/cudos_topics")
def get_cudos_topics(
    course_id: int = Body(...),
    semester_id: int = Body(...),
    section_id: int = Body(...),
    db: Session = Depends(get_db)
):
    try:
        imported_ids = [
            t.topic_id for t in db.query(LMSMapInstructorTopic.topic_id).filter(
                LMSMapInstructorTopic.crs_id == course_id,
                LMSMapInstructorTopic.section_id == section_id
            ).all()
        ]
        query = db.query(CudosTopic).filter(
            CudosTopic.course_id == course_id,
            CudosTopic.semester_id == semester_id
        )
        # Return ALL topics with import status flag so frontend can show status
        all_topics = query.all()
        
        return [
            {
                "topic_id":        t.topic_id,
                "topic_code":      t.topic_code,
                "topic_title":     t.topic_title,
                "topic_hrs":       t.topic_hrs,
                "num_of_sessions": t.num_of_sessions,
                "is_imported":     t.topic_id in imported_ids,
                # Current instructor for already-imported topics
                "instructor_id":   None,
                "instructor_name": None,
            }
            for t in all_topics
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# IMPORT SELECTED CUDOS TOPICS WITH INSTRUCTOR
# =========================================================

@router.post("/import_cudos_topics")
def import_cudos_topics(
    course_id: int = Body(...),
    semester_id: int = Body(...),
    section_id: int = Body(...),
    topic_ids: list = Body(...),
    instructor_id: int = Body(...),
    academic_batch_id: int = Body(...),
    created_by: int = Body(1),
    db: Session = Depends(get_db)
):
    try:
        imported_count = 0
        for topic_id in topic_ids:
            exists = db.query(LMSMapInstructorTopic).filter(
                LMSMapInstructorTopic.topic_id == topic_id,
                LMSMapInstructorTopic.crs_id == course_id,
                LMSMapInstructorTopic.section_id == section_id
            ).first()
            if not exists:
                new_mapping = LMSMapInstructorTopic(
                    academic_batch_id=academic_batch_id,
                    semester_id=semester_id,
                    crs_id=course_id,
                    section_id=section_id,
                    topic_id=topic_id,
                    instructor_id=instructor_id,
                    created_by=created_by
                )
                db.add(new_mapping)
                imported_count += 1
            else:
                # Update instructor if re-importing
                if instructor_id:
                    exists.instructor_id = instructor_id
        db.commit()
        if imported_count == 0:
            return {"status": "success", "message": "All selected topics already imported"}
        return {"status": "success", "message": f"Successfully imported {imported_count} topics"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# TOPIC SCHEDULES
# =========================================================

@router.post("/topic_schedules")
def get_topic_schedules(
    mapping_id: int = Body(...),
    db: Session = Depends(get_db)
):
    try:
        mapping = db.query(LMSMapInstructorTopic).filter(
            LMSMapInstructorTopic.inst_map_id == mapping_id
        ).first()
        if not mapping:
            raise HTTPException(status_code=404, detail="Topic mapping not found")

        schedules = db.query(TopicLessonSchedule).filter(
            TopicLessonSchedule.topic_id == mapping.topic_id
        ).order_by(TopicLessonSchedule.lesson_schedule_id).all()

        result = []
        for idx, s in enumerate(schedules):
            portion_val = s.portion_per_hour if s.portion_per_hour and s.portion_per_hour != "N/A" else ""

            result.append({
                "schedule_id":          s.lesson_schedule_id,
                "topic_id":             s.topic_id,
                "session_number":       idx + 1,
                "portion_to_be_covered": portion_val,
                "conduction_date":      s.conduction_date.isoformat()       if s.conduction_date      else None,
                "actual_delivery_date": s.actual_delivery_date.isoformat()  if s.actual_delivery_date else None,
            })
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# UPDATE SCHEDULE — saves planned & actual dates
# =========================================================

@router.put("/update_schedule/{schedule_id}")
def update_schedule(
    schedule_id: int,
    request: UpdateScheduleRequest,
    db: Session = Depends(get_db)
):
    try:
        schedule = db.query(TopicLessonSchedule).filter(
            TopicLessonSchedule.lesson_schedule_id == schedule_id
        ).first()

        if not schedule:
            raise HTTPException(status_code=404, detail="Schedule not found")

        # ✅ GET MAPPING (VERY IMPORTANT)
        mapping = db.query(LMSMapInstructorTopic).filter(
            LMSMapInstructorTopic.topic_id == schedule.topic_id
        ).first()

        # ✅ SET REQUIRED FIELDS (FIXES 500 ERROR)
        if mapping:
            schedule.academic_batch_id = mapping.academic_batch_id
            schedule.semester_id = mapping.semester_id
            schedule.course_id = mapping.crs_id

        # ✅ UPDATE DATES gracefully
        if request.conduction_date:
            schedule.conduction_date = datetime.strptime(request.conduction_date, "%Y-%m-%d").date()
        elif request.conduction_date == "":
            schedule.conduction_date = None

        if request.actual_delivery_date:
            schedule.actual_delivery_date = datetime.strptime(request.actual_delivery_date, "%Y-%m-%d").date()
        elif request.actual_delivery_date == "":
            schedule.actual_delivery_date = None

        # ✅ CRITICAL FIX for portion_to_be_covered
        # If passed explicitly, save it. Otherwise fallback to current or "N/A".
        if request.portion_to_be_covered is not None:
            schedule.portion_per_hour = request.portion_to_be_covered if request.portion_to_be_covered else "N/A"

        db.commit()
        db.refresh(schedule)

        return {"status": "success", "message": "Schedule updated successfully"}

    except Exception as e:
        db.rollback()
        print("❌ ERROR:", str(e))   # 🔥 IMPORTANT DEBUG
        raise HTTPException(status_code=500, detail=str(e))

# =========================================================
# ADD SCHEDULE (Add More button → new row in lesson schedule table)
# =========================================================

@router.post("/add_schedule")
def add_schedule(
    mapping_id: int = Body(...),
    session_number: int = Body(...),
    portion_to_be_covered: Optional[str] = Body(None),
    conduction_date: str = Body(None),
    actual_delivery_date: str = Body(None),
    created_by: int = Body(1),
    db: Session = Depends(get_db)
):
    try:
        mapping = db.query(LMSMapInstructorTopic).filter(
            LMSMapInstructorTopic.inst_map_id == mapping_id
        ).first()
        if not mapping:
            raise HTTPException(status_code=404, detail="Topic mapping not found")

        conduction_dt = None
        if conduction_date and str(conduction_date).strip():
            try:
                conduction_dt = datetime.strptime(str(conduction_date).strip(), "%Y-%m-%d").date()
            except ValueError:
                pass

        actual_dt = None
        if actual_delivery_date and str(actual_delivery_date).strip():
            try:
                actual_dt = datetime.strptime(str(actual_delivery_date).strip(), "%Y-%m-%d").date()
            except ValueError:
                pass

        new_schedule = TopicLessonSchedule(
            topic_id = mapping.topic_id,
            portion_per_hour = portion_to_be_covered or "N/A",
            academic_batch_id = mapping.academic_batch_id,
            semester_id = mapping.semester_id,
            course_id = mapping.crs_id,
            conduction_date = conduction_dt,
            actual_delivery_date = actual_dt,
            created_by = created_by
        )
        db.add(new_schedule)
        db.flush() # Important: needed to get new_schedule.lesson_schedule_id

        db.commit()
        db.refresh(new_schedule)
        return {
            "status": "success",
            "message": "Schedule added successfully",
            "schedule_id": new_schedule.lesson_schedule_id
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# ADD EXTRA CLASS
# =========================================================

@router.post("/add_extra_class")
def add_extra_class(
    mapping_id: int = Body(...),
    class_date: str = Body(...),
    start_time: str = Body(None),
    end_time: str = Body(None),
    notes: str = Body(""),
    created_by: int = Body(1),
    db: Session = Depends(get_db)
):
    try:
        mapping = db.query(LMSMapInstructorTopic).filter(
            LMSMapInstructorTopic.inst_map_id == mapping_id
        ).first()
        if not mapping:
            raise HTTPException(status_code=404, detail="Topic mapping not found")
        class_dt = datetime.strptime(str(class_date).strip(), "%Y-%m-%d").date()
        new_schedule = TopicLessonSchedule(
            topic_id=mapping.topic_id,
            conduction_date=class_dt,
            actual_delivery_date=class_dt,
            created_by=created_by
        )
        db.add(new_schedule)
        db.commit()
        db.refresh(new_schedule)
        return {"status": "success", "message": "Extra class added successfully", "schedule_id": new_schedule.lesson_schedule_id}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# ADD NEW TOPIC
# =========================================================

@router.post("/add_new_topic")
def add_new_topic(
    request: AddNewTopicRequest,
    db: Session = Depends(get_db)
):
    """🔥 FIXED: Duplicate instructors + 500 error prevention"""
    print(f"🔍 DEBUG add_new_topic payload: {request.dict()}")  
    
    try:
        # 🔥 EXTRACT + VALIDATE (with existence checks)
        academic_batch_id = int(request.academic_batch_id)
        semester_id = int(request.semester_id)
        course_id = int(request.course_id)
        section_id = int(request.section_id)
        topic_title = str(request.topic_title).strip()
        topic_code = str(request.topic_code).strip()
        topic_content = str(request.topic_content or "")
        topic_hrs = str(request.topic_hrs or "")
        num_of_sessions = int(request.num_of_sessions)
        instructor_id = int(request.instructor_id)
        created_by = int(request.created_by)

        print(f"🔍 Parsed IDs: batch={academic_batch_id}, sem={semester_id}, "
              f"course={course_id}, section={section_id}, instr={instructor_id}")

        # 🔥 VALIDATE FOREIGN KEYS EXIST
        if not db.query(IEMSUsers).filter(IEMSUsers.id == instructor_id).first():
            raise HTTPException(status_code=400, detail=f"Invalid instructor_id: {instructor_id}")
        
        if not db.query(IEMSCourses).filter(IEMSCourses.crs_id == course_id).first():
            raise HTTPException(status_code=400, detail=f"Invalid course_id: {course_id}")

        if not topic_title or not topic_code:
            raise HTTPException(status_code=400, detail="Topic title and code are required")

        # 🔥 DATE PARSING
        actual_dt = actual_dt = request.delivery_date  # ✅ DIRECT USE

        print(f"✅ Validated: topic='{topic_title}', code='{topic_code}', instr={instructor_id}")

        # 🔥 1. CREATE CUDOS TOPIC
        new_topic = CudosTopic(
            topic_code=topic_code,
            topic_title=topic_title, 
            topic_content=topic_content,
            topic_hrs=topic_hrs,
            num_of_sessions=num_of_sessions,
            academic_batch_id=academic_batch_id,
            semester_id=semester_id,
            course_id=course_id,
            actual_delivery_date=actual_dt,
            created_by=created_by,
            created_date=date.today()
        )
        db.add(new_topic)
        db.flush()
        print(f"✅ Topic created: ID={new_topic.topic_id}")

        # 🔥 2. CREATE MAPPING
        new_mapping = LMSMapInstructorTopic(
            academic_batch_id=academic_batch_id,
            semester_id=semester_id,
            crs_id=course_id,
            section_id=section_id,
            topic_id=new_topic.topic_id,
            instructor_id=instructor_id,
            created_by=created_by
        )
        db.add(new_mapping)

        # 🔥 3. CREATE SCHEDULE
        new_schedule = TopicLessonSchedule(
     topic_id=new_topic.topic_id,
      academic_batch_id=academic_batch_id,
    semester_id=semester_id,
    course_id=course_id,
     
    # 🔥 REQUIRED FIELD (MUST NOT BE NULL)
    portion_per_hour="1",

    conduction_date=actual_dt,
    actual_delivery_date=actual_dt,

    created_by=created_by,
    created_date=datetime.now()

        )
        db.add(new_schedule)

        # 🔥 COMMIT ALL
        db.commit()
        db.refresh(new_mapping)
        print(f"✅ SUCCESS: topic_id={new_topic.topic_id}, mapping_id={new_mapping.inst_map_id}")

        return {
            "status": "success",
            "message": "New topic added successfully 🎉", 
            "topic_id": new_topic.topic_id,
            "mapping_id": new_mapping.inst_map_id
        }
    
        existing = db.query(CudosTopic).filter(
        CudosTopic.topic_code == topic_code,
    CudosTopic.course_id == course_id,
    CudosTopic.semester_id == semester_id,
    CudosTopic.academic_batch_id == academic_batch_id
    ).first()
        
        if existing:
            raise HTTPException(status_code=409, detail="Topic code already exists for this course/semester/curriculum")
        
    
    except ValueError as ve:
        db.rollback()
        print(f"❌ VALUE ERROR: {ve}")
        raise HTTPException(status_code=422, detail="Invalid numeric data")
    except HTTPException:
        raise  # Re-raise validation errors
    except Exception as e:
        db.rollback()
        print(f"❌ FATAL ERROR [{type(e).__name__}]: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


router.add_api_route("/comman_function/map-lesson", comman_map_lesson, methods=["POST"])
router.add_api_route("/comman_function/topics", comman_get_topics, methods=["GET"])
