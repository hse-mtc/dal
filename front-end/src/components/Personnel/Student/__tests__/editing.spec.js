/* global jest */
import { mount, createLocalVue } from "@vue/test-utils";
import ElementUI from "element-ui";
import { UserModule } from "@/store";
import { findStudentBasic, findStudentExtra, patchStudent } from "@/api/students";
import StudentGeneral from "../StudentGeneral/StudentGeneral.vue";
import StudentExtra from "../StudentExtra/StudentExtra.vue";

jest.mock("@/store", () => ({
  UserModule: {
    isSuperuser: false,
    permissions: [{ codename: "students.patch.all" }],
    personType: "",
    personId: null,
    personMilgroups: [],
    personMilfaculty: "",
  },
  ReferenceModule: { programs: [], milgroups: [] },
  ChoicesModule: { studentStatuses: [], studentPosts: [] },
}));
jest.mock("@/api/students", () => ({
  findStudentBasic: jest.fn(), findStudentExtra: jest.fn(), patchStudent: jest.fn(),
}));
jest.mock("@/mixins/students", () => ({
  StudentStatusesMixin: {
    data: () => ({ studentStatusesAreLoading: false, studentStatuses: [] }),
    methods: { studentStatusLabelFromValue: value => value },
  },
  StudentPostsMixin: {
    data: () => ({ studentPostsAreLoading: false, studentPosts: [] }),
    methods: { studentPostLabelFromValueOrDefault: value => value },
  },
}));
jest.mock("@/utils/message", () => ({ getError: jest.fn(), patchError: jest.fn() }));

const localVue = createLocalVue();
localVue.use(ElementUI);
const flush = () => new Promise(resolve => setTimeout(resolve, 0));
const basic = () => ({
  id: 12,
  fullname: "Иванов Иван",
  groups: ["Студент"],
  status: "ST",
  post: null,
  milgroup: { id: 2, title: "101", milfaculty: { id: 3, title: "Цикл" } },
  contact_info: { personal_phone_number: "79001234567", corporate_email: "account@example.test", personal_email: "personal@example.test" },
  birth_info: { date: "2005-01-01", country: "Россия", place: "Москва" },
});
const extra = () => ({
  id: 12,
  contact_info: basic().contact_info,
  citizenship: "РФ",
  permanent_address: "Москва",
  passport: {
    series: "1234", code: "123456", ufms_name: "МВД", ufms_code: "123-456", issue_date: "2020-01-01",
  },
  university_info: {
    program: { id: 7, title: "Программа" }, group: "БИВ", card_id: "123", graduation_year: 2029,
  },
});
let wrapper;
async function open(component) {
  wrapper = mount(component, {
    localVue,
    mocks: { $route: { params: { studentId: "12" } } },
    propsData: { milgroup: basic().milgroup },
    stubs: { transition: false, ExpandBox: { template: "<div><slot /></div>" } },
    directives: { maska: () => undefined },
  });
  await flush();
  return wrapper.vm;
}
beforeEach(() => {
  UserModule.permissions = [{ codename: "students.patch.all" }];
  UserModule.personType = "";
  UserModule.personId = null;
  findStudentBasic.mockResolvedValue({ data: basic() });
  findStudentExtra.mockResolvedValue({ data: extra() });
  patchStudent.mockResolvedValue({ data: {} });
});
afterEach(() => wrapper.destroy());

test("cancel discards nested drafts in both sections", async() => {
  let vm = await open(StudentGeneral);
  vm.startModify();
  vm.modifyInfo.birth_info.date = "2004-01-01";
  vm.modifyInfo.contact_info.personal_phone_number = "";
  vm.reset();
  expect(vm.displayInfo.birth_info.date).toBe("2005-01-01");
  expect(vm.displayInfo.contact_info.personal_phone_number).toBe("79001234567");
  wrapper.destroy();
  vm = await open(StudentExtra);
  vm.startModify();
  vm.modifyInfo.university_info.program = 99;
  vm.modifyInfo.passport.ufms_name = "Черновик";
  vm.reset();
  vm.startModify();
  expect(vm.modifyInfo.university_info.program).toBe(7);
  expect(vm.modifyInfo.passport.ufms_name).toBe("МВД");
});

test("general retry clears stale errors and saves only personal fields", async() => {
  UserModule.permissions = [{ codename: "student-personal-data.patch.all" }];
  const vm = await open(StudentGeneral);
  vm.startModify();
  vm.modifyInfo.fullname = "  Петров   Пётр  ";
  vm.modifyInfo.contact_info.personal_phone_number = "8 (999) 123-45-67";
  patchStudent.mockRejectedValueOnce({ response: { status: 400, data: { name: ["Ошибка имени"] } } });
  vm.save();
  await flush();
  expect(vm.errors.name).toBe("Ошибка имени");
  expect(vm.modify).toBe(true);
  vm.save();
  await flush();
  expect(vm.errors).toEqual({});
  expect(patchStudent).toHaveBeenLastCalledWith({
    id: "12",
    surname: "Петров",
    name: "Пётр",
    patronymic: "",
    birth_info: { date: "2005-01-01" },
    contact_info: { personal_phone_number: "89991234567" },
  });
  expect(vm.modify).toBe(false);
});

test("missing optional relations stay absent and empty personal email is explicit", async() => {
  findStudentExtra.mockResolvedValue({ data: { ...extra(), passport: null, university_info: null } });
  const vm = await open(StudentExtra);
  vm.startModify();
  vm.modifyInfo.contact_info.personal_email = "";
  await vm.save();
  expect(patchStudent).toHaveBeenCalledWith({
    id: "12", citizenship: "РФ", permanent_address: "Москва", contact_info: { personal_email: null },
  });
});

test("server and network errors preserve nested drafts and allow retry", async() => {
  const vm = await open(StudentExtra);
  vm.startModify();
  vm.modifyInfo.passport.seriesAndCode = "4321 654321";
  vm.modifyInfo.university_info.program = 9;
  vm.modifyInfo.university_info.group = "БПИ999";
  patchStudent.mockRejectedValueOnce({ response: { status: 400, data: { passport: { code: ["Неверный номер"] } } } });
  await vm.save();
  await vm.$nextTick();
  expect(wrapper.text()).toContain("Неверный номер");
  expect(vm.modify).toBe(true);
  expect(vm.modifyInfo.passport.seriesAndCode).toBe("4321 654321");
  patchStudent.mockRejectedValueOnce(new Error("Network Error"));
  await vm.save();
  await vm.$nextTick();
  expect(wrapper.text()).toContain("Проверьте подключение");
  await vm.save();
  expect(patchStudent).toHaveBeenLastCalledWith(expect.objectContaining({
    passport: expect.objectContaining({ series: "4321", code: "654321" }),
    university_info: expect.objectContaining({ program: 9, group: "БПИ999" }),
  }));
  expect(vm.modify).toBe(false);
});

test("self extra editing remains available while users without permission see no editor", async() => {
  UserModule.personType = "student";
  UserModule.personId = 12;
  UserModule.permissions = [{ codename: "students.patch.self" }];
  let vm = await open(StudentExtra);
  expect(vm.canEditStudent).toBe(true);
  expect(vm.canEditGeneral).toBe(false);
  wrapper.destroy();
  UserModule.personId = 13;
  vm = await open(StudentExtra);
  expect(vm.canEditStudent).toBe(false);
  expect(wrapper.text()).not.toContain("Редактировать");
});

test.each([["general", StudentGeneral], ["extra", StudentExtra]])(
  "%s keeps the saved draft when the refresh request fails",
  async(section, component) => {
    const vm = await open(component);
    vm.startModify();
    if (section === "general") {
      vm.modifyInfo.fullname = "Петров Пётр";
      findStudentBasic.mockRejectedValueOnce({ response: { status: 503 } });
    } else {
      vm.modifyInfo.permanent_address = "Сохранённый новый адрес";
      findStudentExtra.mockRejectedValueOnce({ response: { status: 503 } });
    }
    await vm.save();
    await flush();
    expect(patchStudent).toHaveBeenCalled();
    expect(vm.modify).toBe(true);
    expect(wrapper.find("[role=alert]").text()).toContain("Изменения сохранены");
    expect(section === "general" ? vm.modifyInfo.fullname : vm.modifyInfo.permanent_address)
      .toBe(section === "general" ? "Петров Пётр" : "Сохранённый новый адрес");
  },
);
