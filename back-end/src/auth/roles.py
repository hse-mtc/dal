from auth.models import Permission

OFFICE_GROUP_NAME = "Делопроизводитель"
OFFICE_PERMISSIONS = (
    "applicants.get.all",
    "applicants.put.all",
    "applicants.patch.all",
    "students.get.all",
    "student-personal-data.patch.all",
    "applicant_documents.get.all",
    "reference-books.get.all",
    "milgroups.get.all",
    "exercise_results.get.all",
    "exercise_results.post.all",
    "exercise_results.patch.all",
    "exercise_results.delete.all",
)


def get_office_permissions():
    result = []
    for codename in OFFICE_PERMISSIONS:
        viewset, method, scope = codename.split(".")
        result.append(
            Permission.objects.get(
                viewset=viewset,
                method=method,
                scope=getattr(Permission.Scope, scope.upper()),
            )
        )
    return result
