from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth import create_access_token, get_current_user, hash_password, require_admin, verify_password
from app.database import Base, SessionLocal, engine, get_db
from app.models import Course, Enrollment, User
from app.schemas import CourseCreate, CourseOut, EnrollmentOut, LoginData, Token, UserCreate, UserOut
from app.settings import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.email == settings.admin_email.lower()))
        if not admin:
            db.add(User(full_name="Платформа әкімшісі", email=settings.admin_email.lower(), password_hash=hash_password(settings.admin_password), role="admin"))
            db.commit()
        if db.scalar(select(Course.id).limit(1)) is None:
            db.add_all([
                Course(title="Python бағдарламалау негіздері", category="Бағдарламалау", description="Python тілінің негіздерін үйреніп, алғашқы бағдарламаларыңызды жасаңыз.", instructor="Айдана Сәрсенова", duration_hours=24, level="Бастапқы"),
                Course(title="Веб-дизайн және UX", category="Дизайн", description="Қолданушыға ыңғайлы интерфейс пен веб-дизайнның басты қағидаларын меңгеріңіз.", instructor="Нұрлан Әлиев", duration_hours=18, level="Орташа"),
                Course(title="Деректерді талдау", category="Деректер", description="Деректерді дайындау, талдау және нәтижені түсінікті визуализациялау тәсілдері.", instructor="Мадина Ораз", duration_hours=30, level="Орташа"),
            ])
            db.commit()
    yield


app = FastAPI(title="Online Course Registration Platform", description="Қазақ тіліндегі онлайн курстар платформасының API интерфейсі", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", include_in_schema=False)
def homepage():
    return FileResponse("app/static/index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "online-course-platform"}


@app.post("/api/auth/register", response_model=Token, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    email = str(data.email).lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Бұл электрондық пошта тіркелген")
    user = User(full_name=data.full_name.strip(), email=email, password_hash=hash_password(data.password), role="student")
    db.add(user)
    db.commit()
    db.refresh(user)
    return Token(access_token=create_access_token(user), user=user)


@app.post("/api/auth/login", response_model=Token)
def login(data: LoginData, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == str(data.email).lower()))
    if not user or not verify_password(data.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=401, detail="Электрондық пошта немесе құпиясөз қате")
    return Token(access_token=create_access_token(user), user=user)


@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@app.get("/api/courses", response_model=list[CourseOut])
def list_courses(q: str | None = None, category: str | None = None, db: Session = Depends(get_db)):
    statement = select(Course).where(Course.is_published.is_(True)).order_by(Course.id.desc())
    if q:
        statement = statement.where(Course.title.ilike(f"%{q.strip()}%"))
    if category:
        statement = statement.where(Course.category == category)
    return db.scalars(statement).all()


@app.get("/api/courses/categories", response_model=list[str])
def categories(db: Session = Depends(get_db)):
    return db.scalars(select(Course.category).where(Course.is_published.is_(True)).distinct().order_by(Course.category)).all()


@app.get("/api/courses/{course_id}", response_model=CourseOut)
def course_detail(course_id: int, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if not course or not course.is_published:
        raise HTTPException(status_code=404, detail="Курс табылмады")
    return course


@app.post("/api/courses", response_model=CourseOut, status_code=201)
def create_course(data: CourseCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    course = Course(**data.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@app.patch("/api/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: int, data: CourseCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Курс табылмады")
    for key, value in data.model_dump().items():
        setattr(course, key, value)
    db.commit()
    db.refresh(course)
    return course


@app.delete("/api/courses/{course_id}", status_code=204)
def delete_course(course_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Курс табылмады")
    db.delete(course)
    db.commit()


@app.post("/api/courses/{course_id}/enroll", response_model=EnrollmentOut, status_code=201)
def enroll(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    course = db.get(Course, course_id)
    if not course or not course.is_published:
        raise HTTPException(status_code=404, detail="Курс табылмады")
    existing = db.scalar(select(Enrollment).where(Enrollment.student_id == user.id, Enrollment.course_id == course_id))
    if existing:
        raise HTTPException(status_code=409, detail="Сіз бұл курсқа тіркелгенсіз")
    enrollment = Enrollment(student_id=user.id, course_id=course_id)
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return db.scalar(select(Enrollment).options(joinedload(Enrollment.course)).where(Enrollment.id == enrollment.id))


@app.get("/api/enrollments/me", response_model=list[EnrollmentOut])
def my_enrollments(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.scalars(select(Enrollment).options(joinedload(Enrollment.course)).where(Enrollment.student_id == user.id).order_by(Enrollment.id.desc())).all()


@app.delete("/api/enrollments/{enrollment_id}", status_code=204)
def cancel_enrollment(enrollment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    enrollment = db.get(Enrollment, enrollment_id)
    if not enrollment:
        raise HTTPException(status_code=404, detail="Тіркелу табылмады")
    if enrollment.student_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Бұл тіркелуді өзгертуге рұқсат жоқ")
    db.delete(enrollment)
    db.commit()


@app.get("/api/admin/enrollments")
def all_enrollments(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.execute(select(Enrollment, User, Course).join(User, Enrollment.student_id == User.id).join(Course, Enrollment.course_id == Course.id).order_by(Enrollment.id.desc())).all()
    return [{"id": item.id, "student": student.full_name, "email": student.email, "course": course.title, "enrolled_at": item.enrolled_at, "status": item.status} for item, student, course in rows]


@app.get("/api/admin/courses", response_model=list[CourseOut])
def all_courses(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return db.scalars(select(Course).order_by(Course.id.desc())).all()


@app.get("/api/admin/students", response_model=list[UserOut])
def all_students(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return db.scalars(select(User).where(User.role == "student").order_by(User.id.desc())).all()
