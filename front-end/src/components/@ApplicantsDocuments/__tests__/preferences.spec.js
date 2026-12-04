import { normalizePreferences } from "../preferences";

const columns = [
  {
    key: "fullname", required: true, width: 280, minWidth: 200,
  },
  { key: "mean_grade", width: 140, minWidth: 100 },
  { key: "passport", width: 180, minWidth: 100 },
];

test("stored preferences cannot restore forbidden fields or hide required identity", () => {
  const saved = { selected: ["passport", "removed"], widths: { passport: 300, removed: 400 } };
  expect(normalizePreferences(saved, columns.slice(0, 2))).toEqual({
    selected: ["fullname"], widths: { fullname: 280, mean_grade: 140 },
  });
});

test("new fields use defaults on reset and do not expand an existing custom selection", () => {
  const saved = { selected: ["fullname", "mean_grade"], widths: { mean_grade: 180 } };
  expect(normalizePreferences(saved, columns).selected).toEqual(["fullname", "mean_grade"]);
  expect(normalizePreferences({}, columns).selected).toEqual(["fullname", "mean_grade", "passport"]);
});

test("invalid widths cannot collapse cells or force an unbounded table", () => {
  const saved = { selected: "broken", widths: { fullname: 1, mean_grade: 90000, passport: "180" } };
  expect(normalizePreferences(saved, columns)).toEqual({
    selected: ["fullname", "mean_grade", "passport"],
    widths: { fullname: 200, mean_grade: 800, passport: 180 },
  });
});

test("turning pinning off survives storage and later column changes; reset restores automatic behavior", () => {
  const saved = { selected: ["fullname"], widths: {}, pinIdentity: false };
  const restored = normalizePreferences(JSON.parse(JSON.stringify(saved)), columns);
  const resized = normalizePreferences({ ...restored, widths: { mean_grade: 200 } }, columns);
  expect(resized.pinIdentity).toBe(false);
  expect(normalizePreferences({}, columns).pinIdentity).toBeUndefined();
  expect(normalizePreferences({ pinIdentity: "false" }, columns).pinIdentity).toBeUndefined();
});
