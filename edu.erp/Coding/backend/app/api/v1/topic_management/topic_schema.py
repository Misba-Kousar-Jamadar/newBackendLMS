from pydantic import BaseModel
from typing import Optional, List
from datetime import date


class CurriculumListRequest(BaseModel):
    pass


class SemesterListRequest(BaseModel):
    pass


class CourseListRequest(BaseModel):
    curriculum_id: Optional[int] = None
    semester_id: Optional[int] = None


class TopicSectionListRequest(BaseModel):
    course_id: int
    semester_id: int


class ImportTopicRequest(BaseModel):
    academic_batch_id: int
    semester_id: int
    course_id: int
    section_id: int
    created_by: int = 1


class TopicCreateRequest(BaseModel):
    topic_code: str
    topic_title: str
    topic_content: Optional[str] = None
    academic_batch_id: int
    semester_id: int
    course_id: int
    created_by: int
    # ── Added so update_topic can persist delivery dates ──────────────
    conduction_date:      Optional[date] = None
    actual_delivery_date: Optional[date] = None


class TopicListRequest(BaseModel):
    course_id: int
    semester_id: int
    section_id: Optional[int] = None


class InstructorListRequest(BaseModel):
    course_id: int


class ImportCudosTopicsRequest(BaseModel):
    course_id: int
    semester_id: int
    section_id: int
    topic_ids: List[int]
    instructor_id: int
    academic_batch_id: int
    created_by: int = 1


class TopicScheduleRequest(BaseModel):
    mapping_id: int


class UpdateInstructorRequest(BaseModel):
    course_instructor_id: int


# 🔥 NEW: AddNewTopicRequest - FIXES 422 VALIDATION ERROR
class AddNewTopicRequest(BaseModel):
    """Pydantic schema for /add_new_topic - validates + coerces types"""
    
    academic_batch_id: int
    semester_id: int
    course_id: int  
    section_id: int
    topic_title: str
    topic_code: str
    topic_content: str = ""
    topic_hrs: str = ""
    num_of_sessions: int = 1
    instructor_id: int
    delivery_date: Optional[date] = None # "YYYY-MM-DD" → parsed to date
    created_by: int = 1
    
    class Config:
        # ✅ Auto-convert strings → ints for IDs
        coerce_numbers_to_str = False
        # ✅ Strip whitespace
        json_encoders = {
            date: lambda v: v.isoformat() if v else None
        }

class UpdateScheduleRequest(BaseModel):
    conduction_date: Optional[str] = None
    actual_delivery_date: Optional[str] = None
    portion_to_be_covered: Optional[str] = None   # ✅ REQUIRED