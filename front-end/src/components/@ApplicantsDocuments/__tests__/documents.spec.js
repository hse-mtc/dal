/* global jest */
import { createLocalVue, mount } from "@vue/test-utils";
import ElementUI from "element-ui";
import Vue from "vue";
import { getApplicantDocuments } from "@/api/applicants";
import Table from "../Table.vue";
import ApplicantDocuments from "../ApplicantDocuments.vue";

jest.mock("@/api/applicants", () => ({ getApplicantDocuments: jest.fn() }));
jest.mock("@/store", () => ({ UserModule: { email: "study.office@example.test" } }));
jest.mock("@/utils/permissions", () => ({ hasPermission: () => true }));
jest.mock("@/utils/djangoAdmin", () => ({ getApplicantAdminUrl: () => "/admin/" }), { virtual: true });
jest.mock("@/common/inputs", () => ({ SelectInput: {}, SingleCheckbox: {}, NumberInput: {} }));
jest.mock("@/api/reference-book", () => ({ getMilSpecialtiesSelectableByProgram: jest.fn() }));

const localVue = createLocalVue();
localVue.use(ElementUI);

test("changing filtered applicant rows does not show a previous applicant's pending documents", async() => {
  let finishFirst;
  getApplicantDocuments.mockImplementationOnce(() => new Promise(resolve => { finishFirst = resolve; }))
    .mockResolvedValueOnce({ data: [{ id: "b", name: "B.docx" }] });
  const wrapper = mount(Table, {
    localVue,
    mocks: { $style: {}, $route: { query: { campus: "MO", search: "Applicant" } } },
    propsData: {
      data: [{ id: 1, fullname: "Applicant A" }], startIndex: 0, onChange: jest.fn(), availableKeys: ["fullname"],
    },
    stubs: { "el-button": true, "el-dialog": true, "router-link": { name: "RouterLink", props: ["to"], render: h => h("a") } },
  });
  await Vue.nextTick();
  expect(wrapper.find({ name: "RouterLink" }).props("to")).toEqual({
    name: "ApplicantCard", params: { applicantId: 1 }, query: { campus: "MO", search: "Applicant" },
  });
  const first = wrapper.find(ApplicantDocuments).vm;
  first.open();
  first.visible = false;
  await wrapper.setProps({ data: [{ id: 2, fullname: "Applicant B" }] });
  await Vue.nextTick();
  const second = wrapper.find(ApplicantDocuments).vm;
  second.open();
  finishFirst({ data: [{ id: "a", name: "A.docx" }] });
  await Promise.resolve();
  await Vue.nextTick();
  expect(getApplicantDocuments.mock.calls.map(args => args[0])).toEqual([1, 2]);
  expect(second.documents).toEqual([{ id: "b", name: "B.docx" }]);
  wrapper.destroy();
});
