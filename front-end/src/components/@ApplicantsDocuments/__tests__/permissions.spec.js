/* eslint-env jest */
import { shallowMount } from "@vue/test-utils";
import { UserModule } from "@/store";
import { isApplicantOnly } from "@/utils/permissions";
import Table from "../Table.vue";

jest.mock("@/store", () => ({
  UserModule: {
    permissions: [],
    isSuperuser: false,
    isStaff: false,
    email: "",
  },
}));
jest.mock("@/api/reference-book", () => ({
  getMilSpecialtiesSelectableByProgram: jest.fn(),
}));
jest.mock("@/api/applicants", () => ({
  getApplicantDocuments: jest.fn(),
  getApplicantDocument: jest.fn(),
}));
jest.mock("@/utils/djangoAdmin", () => ({ getApplicantAdminUrl: jest.fn() }));

function permissions(...codenames) {
  UserModule.permissions = codenames.map(codename => ({ codename }));
}

function mountTable() {
  return shallowMount(Table, {
    propsData: { data: [], startIndex: 0 },
    mocks: { $style: {} },
    stubs: { PrimeTable: { template: "<div><slot /></div>" }, PrimeColumn: true },
  });
}

beforeEach(() => {
  UserModule.isSuperuser = false;
  UserModule.isStaff = false;
  permissions();
});

test("office permissions expose admission fields and editors even with the legacy email", () => {
  UserModule.email = "study.office@example.com";
  permissions("applicants.get.all", "applicants.patch.all", ...["get", "post", "patch", "delete"].map(
    method => `exercise_results.${method}.all`,
  ));
  const table = mountTable();
  expect(table.vm.fields).toHaveProperty("medical_examination");
  expect(table.vm.fields).toHaveProperty("physical_entry");
  expect(table.vm.fields).toHaveProperty("benefit_bases");
  expect(table.vm.isEditable("benefit_bases")).toBe(true);
  expect(table.vm.editableFields).toContain("mean_grade");
  table.destroy();
});

test.each(["study.office@example.com", "reader@example.com"])("read-only access has no editors regardless of email %s", email => {
  UserModule.email = email;
  permissions("applicants.get.all");
  const table = mountTable();
  expect(table.vm.fields).toHaveProperty("medical_examination");
  expect(table.vm.fields).not.toHaveProperty("physical_entry");
  expect(table.vm.fields).toHaveProperty("benefit_bases");
  expect(table.vm.isEditable("benefit_bases")).toBe(false);
  expect(table.vm.editableFields).toEqual([]);
  table.destroy();
});

test("applicant membership does not hide explicitly granted office navigation", () => {
  permissions("applicant.applicant.self", "applicants.get.self");
  expect(isApplicantOnly()).toBe(true);
  permissions("applicant.applicant.self", "applicants.get.all");
  expect(isApplicantOnly()).toBe(false);
});
