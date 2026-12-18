import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const WEB_ROOT = path.resolve(import.meta.dirname, "..");

function extractLocaleKeys(filePath) {
  const src = fs.readFileSync(filePath, "utf8");
  const keys = [];
  for (const match of src.matchAll(/^\s{2}([a-zA-Z0-9_]+):\s*"([^"]*)"/gm)) {
    keys.push({ key: match[1], value: match[2] });
  }
  return keys;
}

test("all modular i18n locale files (en, kn, hi, ta) share identical non-empty keys", () => {
  const langs = ["en", "kn", "hi", "ta"];
  const maps = {};
  for (const lang of langs) {
    const entries = extractLocaleKeys(path.join(WEB_ROOT, "src", "i18n", "locales", `${lang}.ts`));
    assert.ok(entries.length >= 35, `Expected at least 35 locale keys in ${lang}.ts`);
    for (const { key, value } of entries) {
      assert.ok(value.trim().length > 0, `Empty value for key "${key}" in ${lang}.ts`);
    }
    maps[lang] = new Set(entries.map((e) => e.key));
  }
  const baseKeys = [...maps.en];
  for (const lang of ["kn", "hi", "ta"]) {
    for (const k of baseKeys) {
      assert.ok(maps[lang].has(k), `Missing translation key "${k}" in locales/${lang}.ts`);
    }
  }
});

test("static WHO/MoHFW guidance, FAQ, and prevention JSONs support en/kn/hi/ta cleanly", () => {
  const guidance = JSON.parse(
    fs.readFileSync(path.join(WEB_ROOT, "src", "content", "guidance.v1.json"), "utf8")
  );
  for (const lang of ["en", "kn", "hi", "ta"]) {
    assert.ok(guidance.medical_disclaimer[lang]?.length > 10);
    assert.ok(guidance.dos.length >= 4);
    assert.ok(guidance.donts.length >= 4);
  }

  const faq = JSON.parse(
    fs.readFileSync(path.join(WEB_ROOT, "src", "content", "guidance_assistant_faq.v1.json"), "utf8")
  );
  for (const lang of ["en", "kn", "hi", "ta"]) {
    assert.ok(faq.dosage_refusal_message[lang]?.length > 10);
    assert.ok(faq.fallback_emergency_message[lang]?.length > 10);
    for (const entry of faq.entries) {
      assert.ok(entry.question[lang]?.length > 3, `Missing FAQ question in ${lang}`);
      assert.ok(entry.answer[lang]?.length > 10, `Missing FAQ answer in ${lang}`);
    }
  }

  const community = JSON.parse(
    fs.readFileSync(path.join(WEB_ROOT, "src", "content", "prevention_recovery.v1.json"), "utf8")
  );
  for (const lang of ["en", "kn", "hi", "ta"]) {
    assert.ok(community.healer_redirection.audio_script[lang]?.length > 20);
    assert.ok(community.recovery_checklist.sections.length >= 3);
    for (const q of community.myth_quiz) {
      assert.ok(q.question[lang]?.length > 5);
      assert.ok(q.explanation[lang]?.length > 10);
    }
  }
});

test("offline service worker precaches critical emergency, ASHA, community & OSM tile routes", () => {
  const sw = fs.readFileSync(path.join(WEB_ROOT, "public", "sw.js"), "utf8");
  for (const route of ['"/"', '"/first-aid"', '"/assistant"', '"/hospitals"', '"/asha"', '"/community"', "tile.openstreetmap.org"]) {
    assert.ok(sw.includes(route), `Service worker missing offline cache rule for ${route}`);
  }
});
