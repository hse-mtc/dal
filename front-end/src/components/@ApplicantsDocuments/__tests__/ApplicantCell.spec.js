/* global jest */
import { mount, createLocalVue } from "@vue/test-utils";
import ElementUI from "element-ui";
import Vue from "vue";
import ApplicantCell from "../ApplicantCell.vue";
import { columns } from "../columns";

const localVue = createLocalVue();
localVue.use(ElementUI);
const flush = () => new Promise(resolve => setTimeout(resolve, 0));

test("failed checkbox save keeps the old value and allows a later successful retry", async() => {
  const row = Vue.observable({ id: 8, passport_handed_over: false });
  const onChange = jest.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
  const wrapper = mount(ApplicantCell, {
    localVue,
    propsData: {
      row,
      column: { key: "passport_handed_over", title: "Паспорт", editor: "checkbox" },
      editable: true,
      onChange,
    },
  });
  await wrapper.find("input").setChecked(true);
  await flush();
  expect(row.passport_handed_over).toBe(false);
  expect(wrapper.find("input").element.checked).toBe(false);
  expect(wrapper.find("[role=alert]").text()).toBe("Не сохранено");
  await wrapper.find("input").setChecked(true);
  await flush();
  expect(row.passport_handed_over).toBe(true);
  expect(wrapper.find("[role=alert]").exists()).toBe(false);
  wrapper.destroy();
});

test("milspecialty identity and display stay unchanged until the save succeeds", async() => {
  const row = Vue.observable({ id: 8, milspecialty_id: 1, milspecialty: { id: 1, code: "OLD", title: "Old" } });
  let finish;
  const wrapper = mount(ApplicantCell, {
    localVue,
    propsData: {
      row,
      column: { key: "milspecialty", title: "ВУС", editor: "milspecialty" },
      editable: true,
      options: [{
        value: 2, code: "NEW", title: "New", label: "NEW - New",
      }],
      onChange: () => new Promise(resolve => { finish = resolve; }),
    },
  });
  const save = wrapper.vm.save(2);
  expect(row.milspecialty_id).toBe(1);
  expect(row.milspecialty.code).toBe("OLD");
  finish(true);
  await save;
  await wrapper.vm.$nextTick();
  expect(row.milspecialty_id).toBe(2);
  expect(wrapper.text()).toContain("NEW");
  expect(wrapper.attributes("title")).toBe("New");
  wrapper.destroy();
});

test("read-only cells never call the write callback", async() => {
  const onChange = jest.fn();
  const wrapper = mount(ApplicantCell, {
    localVue,
    propsData: {
      row: { mean_grade: 8 }, column: { key: "mean_grade", editor: "number" }, onChange,
    },
  });
  expect(wrapper.find("button").exists()).toBe(false);
  await wrapper.vm.save(9);
  expect(onChange).not.toHaveBeenCalled();
  wrapper.destroy();
});

test("benefit multi-select preserves the previous array on failure and saves a retry", async() => {
  const row = Vue.observable({ id: 8, benefit_bases: [] });
  const column = columns.find(item => item.key === "benefit_bases");
  const onChange = jest.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
  const wrapper = mount(ApplicantCell, {
    localVue,
    stubs: {
      "el-select": {
        name: "ElSelect",
        props: ["multiple", "value"],
        render: h => h("div"),
      },
    },
    propsData: {
      row, column, options: column.options, editable: true, onChange,
    },
  });
  await wrapper.find("button").trigger("click");
  expect(wrapper.find({ name: "ElSelect" }).props("multiple")).toBe(true);
  wrapper.find({ name: "ElSelect" }).vm.$emit("input", ["SVO"]);
  await flush();
  expect(row.benefit_bases).toEqual([]);
  expect(wrapper.text()).toContain("Не указаны");
  expect(wrapper.find("[role=alert]").exists()).toBe(true);
  await wrapper.find("button").trigger("click");
  wrapper.find({ name: "ElSelect" }).vm.$emit("input", ["SVO"]);
  await flush();
  expect(row.benefit_bases).toEqual(["SVO"]);
  expect(wrapper.text()).toContain("СВО");
  expect(wrapper.find("[role=alert]").exists()).toBe(false);
  wrapper.destroy();
});
