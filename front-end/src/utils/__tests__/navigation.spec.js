/* eslint-env jest */
import router from "@/router";
import { UserModule } from "@/store";
import "@/permission.ts";

jest.mock("@/router", () => ({
  __esModule: true,
  default: { beforeEach: jest.fn(), afterEach: jest.fn() },
  constantRoutes: [{ path: "/", redirect: "/my-materials/" }],
}));
jest.mock("@/store", () => ({
  UserModule: {
    accessToken: "token",
    isSuperuser: false,
    permissions: [],
    getUser: jest.fn().mockResolvedValue({}),
  },
}));
jest.mock("nprogress", () => ({ configure: jest.fn(), start: jest.fn(), done: jest.fn() }));
jest.mock("nprogress/nprogress.css", () => ({}));
jest.mock("@/utils/get-page-title", () => () => "DAL");

const guard = router.beforeEach.mock.calls[0][0];
const materialsRoute = {
  path: "/my-materials/",
  meta: { title: "Мои материалы", permissions: ["subjects.get.self", "papers.get.self", "books.get.self", "favorite-books.get.self", "videos.get.self"] },
};

test.each([false, true])("office landing opens applicants with preserved applicant membership=%s", async applicant => {
  UserModule.permissions = [
    { codename: "applicants.get.all" },
    ...(applicant ? [{ codename: "applicant.applicant.self" }] : []),
  ];
  const next = jest.fn();
  guard(materialsRoute, {}, next);
  await Promise.resolve();
  expect(next).toHaveBeenCalledTimes(1);
  expect(next).toHaveBeenCalledWith({ name: "applications" });
});

test("existing material access keeps its landing page", async() => {
  UserModule.permissions = [{ codename: "videos.get.self" }];
  const next = jest.fn();
  guard(materialsRoute, {}, next);
  await Promise.resolve();
  expect(next).toHaveBeenCalledTimes(1);
  expect(next).toHaveBeenCalledWith();
});
