from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from auth.models import Group, Permission, User
from auth.roles import OFFICE_GROUP_NAME, get_office_permissions
from common.models.universities import Campus


class Command(BaseCommand):
    help = "Add the office role permissions and campus access without resetting existing grants."

    def add_arguments(self, parser):
        parser.add_argument("--group-name", default=OFFICE_GROUP_NAME)
        parser.add_argument("--user", action="append", default=[], dest="emails")

    @transaction.atomic
    def handle(self, *args, **options):
        users = list(User.objects.filter(email__in=options["emails"]))
        missing = set(options["emails"]) - {user.email for user in users}
        if missing:
            raise CommandError("Unknown users: " + ", ".join(sorted(missing)))
        try:
            permissions = get_office_permissions()
        except Permission.DoesNotExist as exc:
            raise CommandError(
                "Run register_permissions before provisioning the office role."
            ) from exc

        group, _ = Group.objects.get_or_create(name=options["group_name"])
        group.permissions.add(*permissions)
        group.user_set.add(*users)
        for user in group.user_set.select_for_update():
            campuses = list(dict.fromkeys([*user.campuses, *Campus.values]))
            if campuses != user.campuses:
                user.campuses = campuses
                user.save(update_fields=["campuses"])
        self.stdout.write(self.style.SUCCESS(f"Office role provisioned: {group.name}"))
