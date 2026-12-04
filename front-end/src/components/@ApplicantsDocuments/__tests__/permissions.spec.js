/* global jest */
import { UserModule } from "@/store";
import ApplicantsDocuments from "@/views/ApplicantsDocuments/index.vue";
import { columns } from "../columns";

jest.mock("@/store", () => ({ UserModule: { permissions: [], isSuperuser: false } }));
jest.mock("@/utils/request", () => jest.fn());
jest.mock("@/components/@ApplicantsDocuments/Table.vue", () => ({ render: h => h("div") }));
jest.mock("@/utils/enums", () => ({ CAMPUSES: { MO: "Москва" }, APPLICATIONS_EXPORT_OPTIONS: {} }));

test("exercise results editors use their own capabilities independently of applicant edits", () => {
  UserModule.permissions = ["applicants.get.all", "exercise_results.get.all", "exercise_results.post.all"]
    .map(codename => ({ codename }));
  const keys = ApplicantsDocuments.computed.editableTableKeys.call({ tableColumns: columns });
  expect(keys).toEqual(["physical_entry"]);
  UserModule.permissions = [{ codename: "applicants.patch.all" }];
  const academicKeys = ApplicantsDocuments.computed.editableTableKeys.call({ tableColumns: columns });
  expect(academicKeys).toContain("mean_grade");
  expect(academicKeys).not.toContain("physical_entry");
});
