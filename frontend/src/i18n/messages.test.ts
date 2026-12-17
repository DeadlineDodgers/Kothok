import { describe, expect, it } from "vitest";
import bnMessages from "../../messages/bn.json";
import enMessages from "../../messages/en.json";

function flattenKeys(
  obj: Record<string, unknown>,
  prefix = "",
): Record<string, string> {
  const result: Record<string, string> = {};
  for (const [key, value] of Object.entries(obj)) {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "object" && value !== null && !Array.isArray(value)) {
      Object.assign(result, flattenKeys(value as Record<string, unknown>, fullKey));
    } else {
      result[fullKey] = String(value);
    }
  }
  return result;
}

describe("i18n message dictionaries (NFR-L-03, NFR-L-02)", () => {
  const enFlat = flattenKeys(enMessages);
  const bnFlat = flattenKeys(bnMessages);

  it("has identical translation keys in English and Bangla", () => {
    expect(Object.keys(bnFlat).sort()).toEqual(Object.keys(enFlat).sort());
  });

  it("has no empty translation strings in either language", () => {
    for (const [key, value] of Object.entries(enFlat)) {
      expect(value.trim(), `en.${key} is empty`).not.toBe("");
    }
    for (const [key, value] of Object.entries(bnFlat)) {
      expect(value.trim(), `bn.${key} is empty`).not.toBe("");
    }
  });

  it("uses Bangla Unicode script in Bangla translations", () => {
    const banglaUnicode = /[\u0980-\u09FF]/;
    expect(bnFlat["common.brand"]).toMatch(banglaUnicode);
    expect(bnFlat["landing.title"]).toMatch(banglaUnicode);
    expect(bnFlat["dashboard.title"]).toMatch(banglaUnicode);
  });
});
