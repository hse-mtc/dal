/* global jest */
import { mount, createLocalVue } from "@vue/test-utils";
import ElementUI from "element-ui";
import lodash from "lodash";
import { UserModule } from "@/store";
import { findApplicantCard, patchApplicantCard } from "@/api/applicants";
import ApplicantCard from "../ApplicantCard.vue";

jest.mock("@/store", () => ({ UserModule: { permissions: [], campuses: ["MO"], isSuperuser: false } }));
jest.mock("@/utils/enums", () => ({ CAMPUSES: { MO: "Москва" } }));
jest.mock("@/utils/allowMobileView", () => ({ __esModule: true, default: jest.fn() }));
jest.mock("@/common/inputs/Select.vue", () => ({ render: h => h("div") }));
jest.mock("@/common/inputs/Date.vue", () => ({ render: h => h("div") }));
jest.mock("@/api/applicants", () => ({ findApplicantCard: jest.fn(), patchApplicantCard: jest.fn() }));
jest.mock("@/api/reference-book", () => ({
  getAvailableForApplicantsProgramsByCampus: jest.fn(() => Promise.resolve({ data: [] })),
  getMilSpecialtiesSelectableByProgram: jest.fn(() => Promise.resolve({ data: [] })),
  getRecruitmentOffices: jest.fn(() => Promise.resolve({ data: [] })),
}));
const localVue = createLocalVue();
localVue.use(ElementUI);
localVue.prototype.lodash = lodash;
const flush = () => new Promise(resolve => setTimeout(resolve, 0));
const record = () => ({
  fullname: "Иванов Иван",
  surname: "Иванов",
  name: "Иван",
  patronymic: "",
  surname_genitive: "Иванова",
  name_genitive: "Ивана",
  patronymic_genitive: "",
  citizenship: "РФ",
  nationality: "Русский",
  marital_status: "Холост",
  permanent_address: "Москва",
  birth_info: { date: "2005-01-01", country: "Россия", place: "Москва" },
  passport: {
    series: "1234", code: "123456", ufms_name: "МВД", ufms_code: "123-456", issue_date: "2020-01-01",
  },
  personal_documents_info: null,
  course_at_submission: null,
  university_info: {
    campus: "MO", program: { id: 7 }, group: "БПИ", card_id: "123", graduation_year: 2029,
  },
  contact_info: { corporate_email: "account@example.test", personal_email: "", personal_phone_number: null },
  photo: null,
  family: [],
  milspecialty: { id: 1 },
  benefit_bases: [],
  recruitment_office: "Военкомат",
});
let wrapper;
async function open() {
  wrapper = mount(ApplicantCard, {
    localVue,
    mocks: { $route: { params: { applicantId: "12" }, query: { campus: "MO", search: "Иван" } } },
    stubs: ["router-link"],
  });
  await flush();
  return wrapper.vm;
}
beforeEach(() => {
  document.body.innerHTML = "<div id=\"app\"></div>";
  Element.prototype.scrollIntoView = jest.fn();
  UserModule.permissions = ["get", "patch"].map(method => ({ codename: `applicants.${method}.all` }));
  findApplicantCard.mockReset();
  patchApplicantCard.mockReset();
  findApplicantCard.mockResolvedValue({ data: record() });
  patchApplicantCard.mockResolvedValue({ data: {} });
});
afterEach(() => { if (wrapper) { wrapper.destroy(); wrapper = null; } });

test("real form inputs keep drafts across sections and save only changed questionnaire fields", async() => {
  const vm = await open();
  expect(wrapper.find("[data-field=\"surname\"] input").element.value).toBe("Иванов");
  wrapper.find("[data-field=\"surname\"] input").setValue("Петров");
  await flush();
  vm.active = "passport";
  await flush();
  wrapper.find("[data-field=\"ufms_name\"] input").setValue("МВД России");
  await flush();
  expect(vm.form.about.surname).toBe("Петров");
  await vm.save();
  expect(patchApplicantCard).toHaveBeenCalledWith("12", { surname: "Петров", passport: { ufms_name: "МВД России" } });
  expect(findApplicantCard).toHaveBeenCalledTimes(2);
  expect(vm.dirty).toBe(false);
  expect(vm.backRoute).toEqual({ name: "applications", query: { campus: "MO", search: "Иван" } });
});

test("cancel restores drafts and explicit empty contacts are saved without filling legacy nulls", async() => {
  const data = record();
  data.contact_info.personal_email = "old@example.test";
  findApplicantCard.mockResolvedValue({ data });
  const vm = await open();
  vm.form.about.name = "Пётр";
  vm.reset();
  expect(vm.form.about.name).toBe("Иван");
  vm.form.contactInfo.personal_email = "";
  await vm.save();
  expect(patchApplicantCard).toHaveBeenCalledWith("12", { contact_info: { personal_email: "" } });
});

test("invalid input blocks submission and server field errors preserve the draft for retry", async() => {
  const vm = await open();
  vm.form.passport.series = "abcd";
  await vm.save();
  expect(patchApplicantCard).not.toHaveBeenCalled();
  expect(vm.active).toBe("passport");
  vm.form.passport.series = "5678";
  patchApplicantCard.mockRejectedValueOnce({ response: { status: 400, data: { passport: { series: ["Неверная серия"] } } } });
  await vm.save();
  await flush();
  expect(wrapper.find("[data-field=\"series\"] .el-form-item__error").text()).toBe("Неверная серия");
  expect(vm.form.passport.series).toBe("5678");
  await vm.save();
  expect(vm.saved).toBe(true);
});

test("successful write with a failed reload prevents another stale save", async() => {
  const vm = await open();
  vm.form.about.name = "Пётр";
  findApplicantCard.mockRejectedValueOnce(new Error("Offline"));
  await vm.save();
  expect(vm.needsReload).toBe(true);
  expect(vm.form.about.name).toBe("Пётр");
  await vm.save();
  expect(patchApplicantCard).toHaveBeenCalledTimes(1);
  await vm.load();
  expect(vm.needsReload).toBe(false);
});

test("readers cannot edit and self-only users cannot load the staff card", async() => {
  UserModule.permissions = [{ codename: "applicants.get.all" }];
  const vm = await open();
  expect(wrapper.find("[data-field=\"surname\"] input").attributes("disabled")).toBe("disabled");
  await vm.save();
  expect(patchApplicantCard).not.toHaveBeenCalled();
  wrapper.destroy(); wrapper = null;
  UserModule.permissions = [{ codename: "applicants.get.self" }];
  findApplicantCard.mockClear();
  await open();
  expect(findApplicantCard).not.toHaveBeenCalled();
  expect(wrapper.text()).toContain("Нет доступа");
});
