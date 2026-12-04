from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet
from rest_framework.request import Request
from rest_framework.response import Response

from drf_spectacular.views import extend_schema

from common.utils.date import get_current_semester_range

from lms.models.marks import Mark
from lms.models.absences import Absence
from lms.models.lessons import Lesson
from lms.models.students import Student
from lms.utils.mixins import StudentQuerySetScopingMixin
from lms.views.students import StudentPermission

from lms.serializers.students import (
    StudentBasicInfoSerializer,
    StudentExtraInfoSerializer,
    StudentSkillsSerializer,
)


class StudentReadOnlyViewSet(StudentQuerySetScopingMixin, ReadOnlyModelViewSet):
    queryset = Student.objects.order_by("surname", "name", "patronymic", "id")
    permission_classes = [StudentPermission]
    scoped_permission_class = StudentPermission
    http_method_names = ["get", "head", "options"]


@extend_schema(tags=["students"])
class StudentBasicInfoViewSet(StudentReadOnlyViewSet):
    serializer_class = StudentBasicInfoSerializer


@extend_schema(tags=["students"])
class StudentExtraInfoViewSet(StudentReadOnlyViewSet):
    serializer_class = StudentExtraInfoSerializer


@extend_schema(tags=["students"])
class StudentSkillsView(StudentReadOnlyViewSet):
    serializer_class = StudentSkillsSerializer


@extend_schema(tags=["students"])
class StudentPerformanceView(StudentQuerySetScopingMixin, APIView):
    queryset = Student.objects.all()
    permission_classes = [StudentPermission]
    scoped_permission_class = StudentPermission
    # pylint:disable=("invalid-name")
    def get(self, request: Request, pk: int) -> Response:
        student = self.get_object()
        date_range = get_current_semester_range()
        marks = Mark.objects.filter(student=student).select_related(
            "lesson", "lesson__subject"
        )
        lessons = Lesson.objects.filter(date__range=date_range).select_related(
            "subject"
        )
        absences_dates = Absence.objects.filter(
            student=student, date__range=date_range
        ).values_list("date", flat=True)
        student_subject_marks = {}
        subject_dates = {}
        response = []
        # find all marks for subject
        for mark in marks:
            student_subject_marks.setdefault(mark.lesson.subject.title, []).extend(
                mark.values
            )
        for lesson in lessons:
            subject_dates.setdefault(lesson.subject.title, []).append(lesson.date)

        for subject, current_marks in student_subject_marks.items():
            avg = sum(current_marks) / len(current_marks)
            student_subject_marks[subject] = avg

        for subject in subject_dates:
            subject_dates[subject] = len(
                set(absences_dates) & set(subject_dates[subject])
            )

        for subject, avg_mark in student_subject_marks.items():
            subject_info = {
                "discipline": subject,
                "average_mark": round(avg_mark, 2),
                "absences": subject_dates[subject],
            }
            response.append(subject_info)

        return Response(response)
