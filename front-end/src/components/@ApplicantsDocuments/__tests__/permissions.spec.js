/* eslint-env jest */
import { createLocalVue, shallowMount } from "@vue/test-utils";
import ElementUI from "element-ui";
import { UserModule } from "@/store";
import { isApplicantOnly } from "@/utils/permissions";
import request from "@/utils/request";
import ApplicantsDocuments from "@/views/ApplicantsDocuments/index.vue";

jest.mock("@/store", () => ({
  UserModule: {
    permissions: [], isSuperuser: false, isStaff: false, email: "", campuses: ["MO"],
  },
}));
jest.mock("@/utils/request", () => jest.fn());
jest.mock("@/utils/enums", () => ({ CAMPUSES: { MO: "Москва" }, APPLICATIONS_EXPORT_OPTIONS: {} }));
jest.mock("@/utils/djangoAdmin", () => ({ getApplicantAdminUrl: jest.fn() }));

const localVue = createLocalVue();
localVue.use(ElementUI);
const exercisePermissions = ["get", "post", "patch", "delete"].map(method => `exercise_results.${method}.all`);

function permissions(...codenames) {
  UserModule.permissions = codenames.map(codename => ({ codename }));
}

function mountPage() {
  return shallowMount({ ...ApplicantsDocuments, beforeCreate: undefined, created: undefined }, {
    localVue,
    mocks: { $style: {}, $route: { query: {} } },
    stubs: { TextInput: { render: h => h("input") } },
  });
}

beforeEach(() => {
  UserModule.isSuperuser = false;
  UserModule.isStaff = false;
  permissions();
});

test("office permissions expose admission fields and editors even with the legacy email", () => {
  UserModule.email = "study.office@example.com";
  permissions("applicants.get.all", "applicants.patch.all", ...exercisePermissions);
  const page = mountPage();
  const table = page.find({ name: "ApplicantsDocumentsTable" });
  expect(table.props("availableKeys")).toEqual(expect.arrayContaining(["medical_examination", "physical_entry", "benefit_bases"]));
  expect(table.props("editableKeys")).toEqual(expect.arrayContaining(["mean_grade", "benefit_bases", "physical_entry"]));
  expect(table.props("showAdminLink")).toBe(false);
  expect(table.props("showCreateStudent")).toBe(false);
  page.destroy();
});

test.each(["study.office@example.com", "reader@example.com"])("read-only access has no editors regardless of email %s", email => {
  UserModule.email = email;
  permissions("applicants.get.all");
  const page = mountPage();
  expect(page.vm.tableColumns.map(column => column.key)).toEqual(expect.arrayContaining(["medical_examination", "benefit_bases"]));
  expect(page.vm.tableColumns.map(column => column.key)).not.toContain("physical_entry");
  expect(page.vm.editableTableKeys).toEqual([]);
  page.destroy();
});

test("physical entry requires all exercise CRUD capabilities independently of applicant edits", () => {
  permissions("applicants.get.all", ...exercisePermissions);
  const writer = mountPage();
  expect(writer.vm.editableTableKeys).toEqual(["physical_entry"]);
  writer.destroy();
  permissions("applicants.get.all", "applicants.patch.all", ...exercisePermissions.slice(0, -1));
  const partial = mountPage();
  expect(partial.vm.editableTableKeys).toContain("mean_grade");
  expect(partial.vm.editableTableKeys).not.toContain("physical_entry");
  expect(partial.vm.tableColumns.map(column => column.key)).not.toContain("physical_entry");
  partial.destroy();
});

test("staff actions retain their staff gate in the table adapter", () => {
  UserModule.isStaff = true;
  permissions("applicants.get.all");
  const page = mountPage();
  const table = page.find({ name: "ApplicantsDocumentsTable" });
  expect(table.props("showAdminLink")).toBe(true);
  expect(table.props("showCreateStudent")).toBe(true);
  page.destroy();
});

test("benefits survive list mapping and save through the applicant detail endpoint", async() => {
  request.mockResolvedValueOnce({
    data: {
      count: 1,
      results: [{
        id: 8, birth_date: "2000-01-01", benefit_bases: ["SVO"], application_process: {},
      }],
    },
  });
  const page = { currentPage: 1, pageSize: 10 };
  await ApplicantsDocuments.methods.fetchData.call(page);
  expect(page.data[0].benefit_bases).toEqual(["SVO"]);
  request.mockResolvedValueOnce({});
  expect(await ApplicantsDocuments.methods.onUpdate.call({}, { id: 8, key: "benefit_bases", value: [] })).toBe(true);
  expect(request).toHaveBeenLastCalledWith(expect.objectContaining({ url: "api/ams/applicants/8/", method: "PATCH", data: { benefit_bases: [] } }));
});

test("applicant membership does not hide explicitly granted office navigation", () => {
  permissions("applicant.applicant.self", "applicants.get.self");
  expect(isApplicantOnly()).toBe(true);
  permissions("applicant.applicant.self", "applicants.get.all");
  expect(isApplicantOnly()).toBe(false);
});
