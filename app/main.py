import logging
import smtplib
from contextlib import asynccontextmanager
from email.message import EmailMessage

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth import create_access_token, get_current_user, hash_password, require_admin, verify_password
from app.database import Base, SessionLocal, engine, get_db
from app.models import Course, CourseApplication, Enrollment, User
from app.schemas import ApplicationStatusUpdate, CourseApplicationCreate, CourseApplicationOut, CourseApplicationReceipt, CourseCreate, CourseOut, EnrollmentOut, LoginData, Token, UserCreate, UserOut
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


def send_application_emails(application: dict):
    if not settings.smtp_host or not settings.smtp_from_email:
        logging.info("Application %s saved; SMTP is not configured", application["id"])
        return
    student_message = EmailMessage()
    student_message["Subject"] = f"Өтінім қабылданды: {application['course_title']}"
    student_message["From"] = settings.smtp_from_email
    student_message["To"] = application["email"]
    student_message.set_content(
        f"Сәлеметсіз бе, {application['full_name']}!\n\n"
        f"{application['course_title']} курсына өтініміңіз қабылданды.\n"
        f"Оқытушы: {application['instructor']}\n"
        f"Бағыты: {application['category']}\n"
        f"Ұзақтығы: {application['duration_hours']} сағат\n"
        f"Сізге ыңғайлы уақыт: {application['preferred_time']}\n\n"
        "Әкімші өтінімді қарап, көрсетілген байланыс деректері арқылы хабарласады."
    )
    admin_message = EmailMessage()
    admin_message["Subject"] = f"Жаңа курс өтінімі #{application['id']}"
    admin_message["From"] = settings.smtp_from_email
    admin_message["To"] = settings.admin_email
    admin_message.set_content(
        f"Студент: {application['full_name']}\nEmail: {application['email']}\n"
        f"Телефон: {application['phone']}\nКурс: {application['course_title']}\n"
        f"Оқытушы: {application['instructor']}\nЫңғайлы уақыт: {application['preferred_time']}\n"
        f"Хабарлама: {application['message'] or '—'}"
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(student_message)
            smtp.send_message(admin_message)
    except (OSError, smtplib.SMTPException):
        logging.exception("Email delivery failed for course application %s", application["id"])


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


@app.post("/api/applications", response_model=CourseApplicationReceipt, status_code=201)
def create_application(data: CourseApplicationCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    course = db.get(Course, data.course_id)
    if not course or not course.is_published:
        raise HTTPException(status_code=404, detail="Курс табылмады")
    application_data = data.model_dump()
    application_data["email"] = str(data.email).lower()
    application = CourseApplication(**application_data)
    db.add(application)
    db.commit()
    db.refresh(application)
    mail_data = {
        "id": application.id,
        "full_name": application.full_name,
        "email": application.email,
        "phone": application.phone,
        "preferred_time": application.preferred_time,
        "message": application.message,
        "course_title": course.title,
        "category": course.category,
        "instructor": course.instructor,
        "duration_hours": course.duration_hours,
    }
    background_tasks.add_task(send_application_emails, mail_data)
    return {"id": application.id, "email_notifications_configured": bool(settings.smtp_host and settings.smtp_from_email)}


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


@app.get("/api/admin/applications")
def all_applications(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.execute(select(CourseApplication, Course).join(Course, CourseApplication.course_id == Course.id).order_by(CourseApplication.id.desc())).all()
    return [{"id": application.id, "full_name": application.full_name, "email": application.email, "phone": application.phone, "preferred_time": application.preferred_time, "message": application.message, "status": application.status, "created_at": application.created_at, "course_title": course.title, "instructor": course.instructor} for application, course in rows]


@app.patch("/api/admin/applications/{application_id}", response_model=CourseApplicationOut)
def update_application_status(application_id: int, data: ApplicationStatusUpdate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    application = db.get(CourseApplication, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Өтінім табылмады")
    application.status = data.status
    db.commit()
    db.refresh(application)
    return application
