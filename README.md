# Bilim — Online Course Registration Platform

Қазақ тіліндегі онлайн курстарға тіркелу платформасы. Курстар каталогын қарауға, іздеуге, санат бойынша сүзуге, тіркелуге және жеке кабинетте жазылған курстарды басқаруға болады. Әкімші курстарды басқарып, студенттердің тіркелулерін қарайды.

## GitHub Pages демо-нұсқасы

`docs/` бумасындағы статикалық демо бірнеше бетті қамтиды: басты бет, курстар каталогы, платформа туралы бет, студент кабинеті және әкімші панелі. Курстың карточкасын таңдағанда толық мәлімет диалог терезесінде ашылады. Демо аккаунт пен жазылулар браузердің `localStorage` жадында сақталады. Әкімші панелін ашу үшін кіру бетінде «Открыть демо-админку» батырмасын таңдаңыз. Бұл демо нақты авторизацияны немесе ортақ дерекқорды қолданбайды. Толық серверлік нұсқада FastAPI, JWT және SQLite жұмыс істейді.

GitHub-та **Settings → Pages → Build and deployment → Source → GitHub Actions** таңдаңыз. `main` тармағына өзгеріс түскенде workflow сайтты жариялайды.

## Мүмкіндіктері

- FastAPI негізіндегі REST API және Swagger құжаттамасы (`/docs`).
- SQLite дерекқоры және SQLAlchemy 2 ORM.
- Студенттік тіркелу және жүйеге кіру; құпиясөз Argon2 арқылы хэштеледі.
- Сегіз сағат жарамды JWT токендері.
- Рөлге негізделген әкімші панелі: курстарды құру, өңдеу, жариялау/жасыру және жою.
- Курс каталогы, атаумен іздеу, санат сүзгісі, студенттің тіркелуі мен бас тартуы.
- Қазақша бейімделгіш веб-интерфейс және әкімші кабинеті.
- Алғашқы іске қосылғанда мысал курстар мен әкімші аккаунты автоматты жасалады.

## Қажетті бағдарламалар

- Python 3.10 немесе жаңарақ.
- Windows PowerShell, macOS Terminal немесе Linux shell.
- Git және GitHub — репозиторийге жариялау үшін.

## Орнату және іске қосу

Жоба бумасына кіріп, виртуалды орта жасаңыз:

```bash
python -m venv .venv
```

Ортаны белсендіріңіз:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Тәуелділіктерді орнатыңыз:

```bash
python -m pip install -r requirements.txt
```

`.env.example` файлын `.env` деп көшіріңіз. `SECRET_KEY` және `ADMIN_PASSWORD` мәндерін өзіңізге ауыстырыңыз. Күшті кездейсоқ кілтті мына командамен жасауға болады:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Серверді қосыңыз:

```bash
uvicorn app.main:app --reload
```

Браузерде ашыңыз:

- Сайт: http://127.0.0.1:8000
- API құжаттамасы: http://127.0.0.1:8000/docs
- Қызмет күйі: http://127.0.0.1:8000/api/health

Әдепкі әкімші деректері `.env` ішінен оқылады. `.env.example` үшін бастапқыда `admin@example.com` және `ChangeMe123!` беріледі. Жария ортада бұл мәндерді міндетті түрде ауыстырыңыз.

## API бағыттары

| Әдіс | Бағыт | Құқық |
|---|---|---|
| POST | `/api/auth/register` | Ашық, студент жасайды |
| POST | `/api/auth/login` | Ашық, JWT қайтарады |
| GET | `/api/auth/me` | Жүйеге кірген пайдаланушы |
| GET | `/api/courses` | Ашық, `q` және `category` сүзгілері бар |
| GET | `/api/courses/categories` | Ашық |
| GET | `/api/courses/{id}` | Ашық |
| POST/PATCH/DELETE | `/api/courses` және `/api/courses/{id}` | Әкімші |
| POST | `/api/courses/{id}/enroll` | Жүйеге кірген пайдаланушы |
| GET | `/api/enrollments/me` | Жүйеге кірген пайдаланушы |
| DELETE | `/api/enrollments/{id}` | Иесі немесе әкімші |
| GET | `/api/admin/enrollments` | Әкімші |
| GET | `/api/admin/students` | Әкімші |

Swagger UI ішінде алдымен `/api/auth/login` арқылы JWT алып, `Authorize` түймесіне `Bearer <token>` енгізіңіз. Login JSON үлгісі:

```json
{"email":"admin@example.com","password":"ChangeMe123!"}
```

## Тестілер

```bash
pytest -q
```

Тестілер тіркелу/кіруді, курсқа тіркелуді, қайталанатын тіркелуді және әкімші құқықтарын тексереді.

## GitHub-қа жариялау

1. GitHub-та бос репозиторий жасаңыз, мысалы `online-course-platform`. README немесе `.gitignore` файлын GitHub-та алдын ала қоспаңыз.
2. Жоба бумасында терминал ашып, орындаңыз:

```bash
git init
git add .
git commit -m "Build online course registration platform"
git branch -M main
git remote add origin https://github.com/USERNAME/online-course-platform.git
git push -u origin main
```

`USERNAME` және репозиторий атауын өз деректеріңізбен ауыстырыңыз. GitHub кіруді сұраса, браузердегі авторизацияны аяқтаңыз. `.env`, виртуалды орта және SQLite дерекқоры `.gitignore` арқылы GitHub-қа қосылмайды.

## Жоба құрылымы

```text
app/
  auth.py          # құпиясөз, JWT, рөлдерді тексеру
  database.py      # SQLAlchemy қосылымы және сессия
  main.py          # FastAPI бағыттары және бастапқы деректер
  models.py        # пайдаланушы, курс, тіркелу кестелері
  schemas.py       # Pydantic валидациясы
  settings.py      # орта айнымалылары
  static/
    index.html     # қазақша веб-бет
    style.css      # интерфейс стилі
    app.js         # интерфейстің әрекеттері
tests/
  test_api.py      # API интеграциялық тестілер
```

## Шектеулер ба кеңейту идеялары

Бұл оқу жобасының демонстрациялық нұсқасы. Өндірістік қолданысқа HTTPS, токенді жаңарту/қайтарып алу, Alembic миграциялары, сұраулар санын шектеу және электрондық поштаны растау қосылуы мүмкін. Дерекқор кестелері әзірше қолданба іске қосылғанда `create_all` арқылы жасалады.
