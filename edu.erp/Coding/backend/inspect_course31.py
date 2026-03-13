from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import DATABASE_URL
from app.db.models import CudosTopic

engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)
db = Session()

course_id=31
topics=db.query(CudosTopic).filter(CudosTopic.course_id==course_id).all()
print('Total topics for course 31:',len(topics))
for t in topics:
    print(t.topic_id, t.topic_code, t.topic_title, t.semester_id, t.academic_batch_id)

db.close()
