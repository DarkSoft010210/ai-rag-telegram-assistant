import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createDesk, operatorDraft } from "../docs/desk.mjs";

const json = path => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
const book = json("../docs/handbook.json");
const index = json("../docs/weights.json");
const resolve = createDesk(book, index);

test("shared acceptance cases route to the expected passage or to review", () => {
  for (const { question, lang, expected } of json("acceptance.json")) {
    const result = resolve(question, lang);
    assert.equal(result.source?.id ?? result.route, expected, question);
    if (result.route === "operator") assert.equal(result.answer, undefined);
  }
});

test("questions retrieve a verbatim source, including across languages", () => {
  for (const article of book.articles) {
    for (const question of [...article.en.examples, ...article.ru.examples]) {
      for (const lang of ["en", "ru"]) {
        const result = resolve(question, lang);
        assert.equal(result.answer, article[lang].answer, question);
        assert.equal(result.source.detail, article[lang].detail);
        assert.equal(result.similarity, 1);
      }
    }
  }
});

test("individual details do not leak into exported drafts", () => {
  for (const q of ["Трек 1234567890", "Receipt for buyer@example.test", "Call +7 900 000 00 00"]) {
    const result = resolve(q);
    assert.equal(result.reason, "individual");
    const draft = operatorDraft(q, result, "Проверка");
    assert.ok(!draft.includes(q));
    assert.match(draft, /Никому не отправлено/);
  }
  assert.throws(() => operatorDraft("Test", resolve("Как вернуть товар?"), ""));
});

test("invalid inputs and an outdated index fail explicitly", () => {
  assert.throws(() => createDesk(book, { ...index, revision: "other" }));
  for (const value of ["", " ", "Q", "x".repeat(501)]) assert.throws(() => resolve(value));
  assert.throws(() => resolve("hello", "es"));
});
