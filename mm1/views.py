from copy import copy
import random

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    CourseForm,
    DepartmentForm,
    InstructorForm,
    MeetingTimeForm,
    RoomForm,
    SectionForm,
)
from .models import Course, Department, Instructor, MeetingTime, Room, Section

POPULATION_SIZE = 30
ELITE_COUNT = 2
TOURNAMENT_SIZE = 3
MUTATION_RATE = 0.08
MAX_GENERATIONS = 300


class Class:
    """One scheduled teaching session."""

    def __init__(self, class_id, department, section, course):
        self.section_id = class_id  # Kept for the existing timetable template.
        self.section = section
        self.department = department
        self.course = course
        self.instructor = None
        self.meeting_time = None
        self.room = None

    def set_instructor(self, instructor):
        self.instructor = instructor

    def set_meetingTime(self, meeting_time):
        self.meeting_time = meeting_time

    def set_room(self, room):
        self.room = room


class Data:
    """Load the scheduling resources once per timetable request."""

    def __init__(self):
        self.rooms = list(Room.objects.all())
        self.meeting_times = list(MeetingTime.objects.all())
        self.sections = list(Section.objects.select_related("department").prefetch_related(
            "department__courses__instructors"
        ))

    def build_class_templates(self):
        if not self.rooms:
            raise ValueError("Add at least one room before generating a timetable.")
        if not self.meeting_times:
            raise ValueError("Add at least one meeting time before generating a timetable.")
        if not self.sections:
            raise ValueError("Add at least one section before generating a timetable.")

        templates = []
        class_id = 1
        for section in self.sections:
            courses = list(section.department.courses.all())
            if not courses and section.course_id:
                courses = [section.course]
            if section.num_class_in_week <= 0:
                raise ValueError(
                    f"Section {section.section_id} must have at least one class per week."
                )
            if not courses:
                raise ValueError(
                    f"Department {section.department.dept_name} has no courses assigned."
                )

            for index in range(section.num_class_in_week):
                course = courses[index % len(courses)]
                instructors = list(course.instructors.all())
                if not instructors:
                    raise ValueError(
                        f"Course {course.course_number} has no instructors assigned."
                    )
                templates.append((class_id, section, course, instructors))
                class_id += 1
        return templates


class Schedule:
    """A candidate timetable represented by a list of class assignments."""

    def __init__(self, templates, rooms, meeting_times):
        self.templates = templates
        self.rooms = rooms
        self.meeting_times = meeting_times
        self.classes = []
        self._fitness = None
        self.initialize()

    def initialize(self):
        self.classes = []
        for class_id, section, course, instructors in self.templates:
            lesson = Class(class_id, section.department, section.section_id, course)
            lesson.set_instructor(random.choice(instructors))
            lesson.set_room(random.choice(self.rooms))
            lesson.set_meetingTime(random.choice(self.meeting_times))
            self.classes.append(lesson)
        self._fitness = None
        return self

    def clone(self):
        candidate = Schedule.__new__(Schedule)
        candidate.templates = self.templates
        candidate.rooms = self.rooms
        candidate.meeting_times = self.meeting_times
        candidate.classes = [copy(lesson) for lesson in self.classes]
        candidate._fitness = None
        return candidate

    def get_classes(self):
        return self.classes

    def get_numbOfConflicts(self):
        return self.conflict_count()

    def conflict_count(self):
        conflicts = 0
        for index, first in enumerate(self.classes):
            try:
                capacity = int(first.course.max_numb_students)
            except (TypeError, ValueError):
                conflicts += 1
                capacity = 0
            if first.room.seating_capacity < capacity:
                conflicts += 1

            for second in self.classes[index + 1:]:
                if first.meeting_time != second.meeting_time:
                    continue
                # A section, instructor, or room cannot be double-booked.
                if first.section == second.section:
                    conflicts += 1
                if first.instructor == second.instructor:
                    conflicts += 1
                if first.room == second.room:
                    conflicts += 1
        return conflicts

    def get_fitness(self):
        if self._fitness is None:
            self._fitness = 1.0 / (1 + self.conflict_count())
        return self._fitness


class Population:
    def __init__(self, size, templates, rooms, meeting_times):
        self.schedules = [
            Schedule(templates, rooms, meeting_times) for _ in range(size)
        ]

    def get_schedules(self):
        return self.schedules


class GeneticAlgorithm:
    def evolve(self, population):
        ranked = sorted(population.get_schedules(), key=lambda item: item.get_fitness(), reverse=True)
        next_generation = [ranked[index].clone() for index in range(min(ELITE_COUNT, len(ranked)))]

        while len(next_generation) < len(ranked):
            parent_a = self._tournament(ranked)
            parent_b = self._tournament(ranked)
            child = parent_a.clone()
            for index in range(len(child.classes)):
                if random.random() < 0.5:
                    child.classes[index] = copy(parent_b.classes[index])
                if random.random() < MUTATION_RATE:
                    template = child.templates[index]
                    _, _, _, instructors = template
                    child.classes[index].set_instructor(random.choice(instructors))
                    child.classes[index].set_room(random.choice(child.rooms))
                    child.classes[index].set_meetingTime(random.choice(child.meeting_times))
            child._fitness = None
            next_generation.append(child)

        population.schedules = next_generation
        return population

    @staticmethod
    def _tournament(ranked):
        candidates = random.sample(ranked, k=min(TOURNAMENT_SIZE, len(ranked)))
        return max(candidates, key=lambda item: item.get_fitness())


def context_manager(schedule):
    context = []
    for lesson in schedule.get_classes():
        context.append({
            "section": lesson.section,
            "class_number": lesson.section_id,
            "dept": lesson.department.dept_name,
            "course": f"{lesson.course.course_name} ({lesson.course.course_number}, {lesson.course.max_numb_students})",
            "room": f"{lesson.room.r_number} ({lesson.room.seating_capacity})",
            "instructor": f"{lesson.instructor.name} ({lesson.instructor.uid})",
            "meeting_time": [
                lesson.meeting_time.pid,
                lesson.meeting_time.day,
                lesson.meeting_time.time,
            ],
        })
    return context


def home(request):
    return render(request, "index.html", {})


def timetable(request):
    try:
        data = Data()
        templates = data.build_class_templates()
        population = Population(
            POPULATION_SIZE, templates, data.rooms, data.meeting_times
        )
    except ValueError as error:
        messages.error(request, str(error))
        return redirect("home")

    genetic_algorithm = GeneticAlgorithm()
    best = max(population.get_schedules(), key=lambda item: item.get_fitness())
    generation = 0

    while best.get_numbOfConflicts() and generation < MAX_GENERATIONS:
        population = genetic_algorithm.evolve(population)
        candidate = max(
            population.get_schedules(), key=lambda item: item.get_fitness()
        )
        if candidate.get_fitness() > best.get_fitness():
            best = candidate
        generation += 1

    context = {
        "schedule": best.get_classes(),
        "sections": Section.objects.all(),
        "times": MeetingTime.objects.all(),
        "conflicts": best.get_numbOfConflicts(),
        "generations": generation,
        "schedule_complete": best.get_numbOfConflicts() == 0,
    }
    return render(request, "timetable.html", context)



def add_instructor(request):
    form = InstructorForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            return redirect('addinstructor')
    context = {
        'form': form
    }
    return render(request, 'adins.html', context)


def inst_list_view(request):
    context = {
        'instructors': Instructor.objects.all()
    }
    return render(request, 'instlist.html', context)


@require_POST
def delete_instructor(request, pk):
    inst = Instructor.objects.filter(pk=pk)
    if request.method == 'POST':
        inst.delete()
        return redirect('editinstructor')


def add_room(request):
    form = RoomForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            return redirect('addroom')
    context = {
        'form': form
    }
    return render(request, 'addrm.html', context)


def room_list(request):
    context = {
        'rooms': Room.objects.all()
    }
    return render(request, 'rmlist.html', context)


@require_POST
def delete_room(request, pk):
    rm = Room.objects.filter(pk=pk)
    if request.method == 'POST':
        rm.delete()
        return redirect('editrooms')


def meeting_list_view(request):
    context = {
        'meeting_times': MeetingTime.objects.all()
    }
    return render(request, 'mtlist.html', context)


def add_meeting_time(request):
    form = MeetingTimeForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            return redirect('addmeetingtime')
        else:
            print('Invalid')
    context = {
        'form': form
    }
    return render(request, 'addmt.html', context)


@require_POST
def delete_meeting_time(request, pk):
    mt = MeetingTime.objects.filter(pk=pk)
    if request.method == 'POST':
        mt.delete()
        return redirect('editmeetingtime')


def course_list_view(request):
    context = {
        'courses': Course.objects.all()
    }
    return render(request, 'crslist.html', context)


def add_course(request):
    form = CourseForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            return redirect('addcourse')
        else:
            print('Invalid')
    context = {
        'form': form
    }
    return render(request, 'adcrs.html', context)


@require_POST
def delete_course(request, pk):
    crs = Course.objects.filter(pk=pk)
    if request.method == 'POST':
        crs.delete()
        return redirect('editcourse')


def add_department(request):
    form = DepartmentForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            return redirect('adddepartment')
    context = {
        'form': form
    }
    return render(request, 'addep.html', context)


def department_list(request):
    context = {
        'departments': Department.objects.all()
    }
    return render(request, 'deptlist.html', context)


@require_POST
def delete_department(request, pk):
    dept = Department.objects.filter(pk=pk)
    if request.method == 'POST':
        dept.delete()
        return redirect('editdepartment')


def add_section(request):
    form = SectionForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            return redirect('addsection')
    context = {
        'form': form
    }
    return render(request, 'addsec.html', context)


def section_list(request):
    context = {
        'sections': Section.objects.all()
    }
    return render(request, 'seclist.html', context)


@require_POST
def delete_section(request, pk):
    sec = Section.objects.filter(pk=pk)
    if request.method == 'POST':
        sec.delete()
        return redirect('editsection')
