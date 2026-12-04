import { mount, createLocalVue } from "@vue/test-utils";
import VueRouter from "vue-router";
import App from "../App.vue";
import allowMobileView from "../utils/allowMobileView";

test("leaving the applicant form keeps the applications route at device width", async() => {
  const localVue = createLocalVue();
  localVue.use(VueRouter);
  document.head.innerHTML = "<meta name=\"viewport\" content=\"width=device-width\">";
  const router = new VueRouter({
    routes: [
      {
        path: "/form",
        name: "ApplicantForm",
        component: { render: h => h("div"), destroyed() { allowMobileView(false); } },
      },
      { path: "/applications", name: "applications", component: { render: h => h("table") } },
    ],
  });
  const wrapper = mount(App, { localVue, router, attachToDocument: true });
  router.push("/form");
  await wrapper.vm.$nextTick();
  await wrapper.vm.$nextTick();
  router.push("/applications");
  await wrapper.vm.$nextTick();
  await wrapper.vm.$nextTick();
  expect(document.getElementById("app").style.minWidth).toBe("0px");
  wrapper.destroy();
});
