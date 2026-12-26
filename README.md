# Intelligent Workforce Management System

A Django application that generates university class timetables using a **genetic algorithm**. It assigns courses to sections, instructors, rooms, and meeting slots while minimizing scheduling conflicts.

## Features

- Manage departments, courses, sections, instructors, rooms, and meeting times through Django forms and the admin site.
- Generate a weekly timetable using a population-based genetic algorithm.
- Penalize room-capacity violations and overlapping assignments for a section, instructor, or room.
- Bound the search so an infeasible configuration cannot leave a web request running forever.
- Display the best schedule found and report whether it is conflict-free.

## Tech stack

- Python 3.10+
- Django 5.2
- SQLite (default development database)
- HTML, CSS, Django templates

## Getting started

Run these commands from the repository root (the directory containing `manage.py`).

```bash
git clone https://github.com/Mohnaa/Intelligent-Workforce-Management.git
cd Intelligent-Workforce-Management

python -m venv .venv
```

Activate the virtual environment:

**macOS / Linux**
```bash
source .venv/bin/activate
```

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies and initialize the database:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The Django admin is available at [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/).

## Configure scheduling data

Before generating a timetable, add:

1. At least one room with its seating capacity.
2. At least one meeting-time slot.
3. Instructors.
4. Courses, each with one or more eligible instructors and an expected class size.
5. Departments, with their courses assigned.
6. Sections, linked to a department and configured with the number of classes per week.

A section's course pool is taken from its department. If the department has no courses assigned, the optional course on the section is used as a fallback. The generator creates exactly `num_class_in_week` sessions per section and cycles through that course pool.

## Scheduling rules

The fitness function treats these as hard constraints:

- A room must have enough seats for the course.
- A section cannot have two classes in the same meeting slot.
- An instructor cannot teach two classes in the same meeting slot.
- A room cannot host two classes in the same meeting slot.

The genetic algorithm uses a population of candidate timetables, tournament selection, elitism, crossover, and mutation. It stops when it finds a zero-conflict schedule or reaches the configured generation limit. Because this is a heuristic search, it does **not** guarantee a solution when the data is infeasible or a valid combination is not found within the search budget. In that case, the page displays the best candidate and its remaining conflict count.

## Run checks and tests

```bash
python manage.py check
python manage.py test
```

GitHub Actions runs the same checks on pushes and pull requests.

## Configuration and security

The project reads `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, and `DJANGO_ALLOWED_HOSTS` from environment variables. Copy `.env.example` as a reference; Django does not automatically load the file, so export the values in your shell or configure them in your hosting platform.

For deployment, set a unique secret key, set `DJANGO_DEBUG=false`, configure allowed hosts, and follow the [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

## Project structure

```text
.
├── M1/                 # Django project settings and URL configuration
├── mm1/                # Models, forms, views, and tests
├── templates/          # Django HTML templates
├── static/              # CSS and image assets
├── manage.py
├── requirements.txt
└── .github/workflows/  # Continuous integration
```

## Known limitations

- The genetic algorithm is stochastic; repeated runs can produce different schedules.
- The current data model uses one meeting slot per class session and does not model multi-slot classes, instructor availability, or preferred time slots.
- Soft preferences and fairness objectives are not currently optimized.
- The SQLite database is intended for local development; production deployments should use a managed database and environment-specific settings.

## License

No license is currently declared. Add a license file before distributing or reusing this project.
