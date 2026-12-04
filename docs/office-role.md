# Office role

DAL uses its custom `auth.Permission`, `Group` and user grants. The office role is a permission preset named `Делопроизводитель`. Email addresses do not identify the role. Membership does not grant staff or superuser status.

## Access matrix

| Operation | Office capability | Boundary |
| --- | --- | --- |
| Applicant lists and details | `applicants.get.all` | All campuses assigned to the office account |
| Applicant questionnaire edits | `applicants.put.all`, `applicants.patch.all` | Existing applicant; owner is preserved |
| Admission fields, academic grade and milspecialty | `applicants.patch.all` | Existing applicant; program/milspecialty validation remains |
| Physical results in the table dialog | `exercise_results.get/post/patch/delete.all` | Existing applicant; owner/campus scope checked by API |
| Applicant and enrolled-student XLSX exports | `applicants.get.all` | Requested campus must be authorized; SELF cannot export other applicants/students |
| Student lists and all parts of the card | `students.get.all` | Global student read scope |
| Personal student data edits | `student-personal-data.patch.all` | Reserved limited capability for the student editor; no broad `students.patch.all` grant |
| Stored applicant documents | `applicant_documents.get.all` | Reserved for stored document retrieval, combined with applicant read and campus checks |
| Reference data | `reference-books.get.all`, `milgroups.get.all` | Required by existing forms and filters |

The personal-data edit and stored-document capabilities are registered here for their separate consumers. This change does not add their endpoints or accept the personal-data grant through the unrestricted student serializer. The editor must keep status, post, milgroup, account links and corporate email outside the office write payload. Existing broader student write permissions retain their meaning.

The preset grants no applicant creation/deletion, student deletion, enrollment, permission administration, staff/superuser status, raw physical score override, or legacy document regeneration. Other existing grants on the account or group continue to apply.

## Provisioning new and existing installations

Run management commands in the backend environment:

```sh
python manage.py register_permissions
python manage.py provision_office_role --user clerk@example.com
```

Repeat `--user` to assign several existing accounts. To upgrade a manually created office group with a different name:

```sh
python manage.py provision_office_role --group-name "Existing office group"
```

The provision command adds the preset permissions and explicitly requested memberships. It adds every configured campus to all members of the selected group, including existing members. It preserves other groups, direct permissions, extra group permissions and existing campus entries. It never selects users by email pattern, creates accounts, changes passwords, or promotes staff/superuser flags. Unknown users or missing registered permissions abort the transaction. Repeating the command is safe.

Do not use `populate` or `prod_populate` to upgrade authorization: they reset other standard groups and seed unrelated data. Administrators may also assign the existing group through DAL's group/user API or Django admin; they must assign all campuses to the account as well. Group membership alone does not replace `User.campuses` on applicant APIs.

## Server and UI checks

The main student API and Basic/Extra/Skills/Performance card APIs share the same ALL, milfaculty, milgroup and SELF scoping. The three supplementary list/detail APIs stay read-only. Applicant export uses the same campus filtering as the applicant list. Physical result CRUD and raw override validate the target applicant scope, including direct API calls. Legacy regeneration is separate from stored document retrieval and is not included in this role.

The applicant table shows admission data regardless of email. Editors require `applicants.patch.all`; the physical dialog requires the four exercise CRUD capabilities; export requires `applicants.get.all`. Existing staff-only enrollment/admin actions remain staff-only. An account with both applicant membership and explicit applicant ALL read rights can use office navigation without losing its other memberships.

For limited student updates, evaluate broad and personal-data scopes separately using `get_scoped_queryset(permission_class)`. A broad SELF grant combined with a limited ALL grant must not enable protected-field changes on other students. Stored document retrieval must check its own permission and authorize the applicant object before contacting storage.
