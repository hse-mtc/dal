import { UserModule } from "@/store";
import { hasPermission } from "@/utils/permissions";

export default {
  computed: {
    id() {
      return this.$route.params.studentId;
    },
    isSuperuser() {
      return UserModule.isSuperuser;
    },
    isOwnProfile() {
      return UserModule.personType === "student" && UserModule.personId === Number(this.id);
    },
    studentEditPermissions() {
      return ["students", "student-personal-data"].flatMap(entity => [
        `${entity}.patch.all`,
        {
          codename: `${entity}.patch.milfaculty`,
          validator: () => this.milgroup?.milfaculty?.id === Number(UserModule.personMilfaculty),
        },
        {
          codename: `${entity}.patch.milgroup`,
          validator: () => (UserModule.personMilgroups || []).includes(this.milgroup?.id),
        },
        {
          codename: `${entity}.patch.self`,
          validator: () => this.isOwnProfile,
        },
      ]);
    },
    canEditStudent() {
      return hasPermission(this.studentEditPermissions);
    },
    canEditGeneral() {
      return hasPermission(this.studentEditPermissions.filter(permission => permission.codename !== "students.patch.self"));
    },
  },
};
