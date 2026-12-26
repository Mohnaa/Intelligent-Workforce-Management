from types import SimpleNamespace

from django.test import TestCase
from django.urls import reverse

from .views import Class, Schedule


def make_lesson(class_id, section, instructor, room, meeting_time, capacity=30):
    department = SimpleNamespace(dept_name="Computer Science")
    course = SimpleNamespace(
        course_name="Algorithms",
        course_number="CS101",
        max_numb_students=str(capacity),
    )
    lesson = Class(class_id, department, section, course)
    lesson.set_instructor(instructor)
    lesson.set_room(room)
    lesson.set_meetingTime(meeting_time)
    return lesson


def make_schedule(lessons):
    schedule = Schedule.__new__(Schedule)
    schedule.classes = lessons
    schedule._fitness = None
    return schedule


class ScheduleConflictTests(TestCase):
    def setUp(self):
        self.room_a = SimpleNamespace(r_number="A101", seating_capacity=40)
        self.room_b = SimpleNamespace(r_number="B202", seating_capacity=40)
        self.teacher_a = SimpleNamespace(uid="T1", name="Teacher One")
        self.teacher_b = SimpleNamespace(uid="T2", name="Teacher Two")
        self.monday_9 = SimpleNamespace(pid="M1", day="Monday", time="9:30 - 10:30")
        self.tuesday_9 = SimpleNamespace(pid="T1", day="Tuesday", time="9:30 - 10:30")

    def test_conflict_free_assignments_have_zero_conflicts(self):
        first = make_lesson(1, "CS-A", self.teacher_a, self.room_a, self.monday_9)
        second = make_lesson(2, "CS-B", self.teacher_b, self.room_b, self.monday_9)
        self.assertEqual(make_schedule([first, second]).conflict_count(), 0)

    def test_same_section_cannot_have_overlapping_classes(self):
        first = make_lesson(1, "CS-A", self.teacher_a, self.room_a, self.monday_9)
        second = make_lesson(2, "CS-A", self.teacher_b, self.room_b, self.monday_9)
        self.assertEqual(make_schedule([first, second]).conflict_count(), 1)

    def test_instructor_cannot_be_double_booked(self):
        first = make_lesson(1, "CS-A", self.teacher_a, self.room_a, self.monday_9)
        second = make_lesson(2, "CS-B", self.teacher_a, self.room_b, self.monday_9)
        self.assertEqual(make_schedule([first, second]).conflict_count(), 1)

    def test_room_cannot_be_double_booked(self):
        first = make_lesson(1, "CS-A", self.teacher_a, self.room_a, self.monday_9)
        second = make_lesson(2, "CS-B", self.teacher_b, self.room_a, self.monday_9)
        self.assertEqual(make_schedule([first, second]).conflict_count(), 1)

    def test_room_capacity_is_a_hard_constraint(self):
        lesson = make_lesson(1, "CS-A", self.teacher_a, self.room_a, self.monday_9, capacity=60)
        self.assertEqual(make_schedule([lesson]).conflict_count(), 1)

    def test_different_time_slots_do_not_conflict(self):
        first = make_lesson(1, "CS-A", self.teacher_a, self.room_a, self.monday_9)
        second = make_lesson(2, "CS-A", self.teacher_a, self.room_a, self.tuesday_9)
        self.assertEqual(make_schedule([first, second]).conflict_count(), 0)


class TimetableViewTests(TestCase):
    def test_missing_setup_shows_a_message_instead_of_crashing(self):
        response = self.client.get(reverse("timetable"))
        self.assertRedirects(response, reverse("home"))
        self.assertContains(self.client.get(reverse("home")), "Add at least one room")
