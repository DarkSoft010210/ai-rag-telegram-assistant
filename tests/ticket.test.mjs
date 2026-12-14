import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ticketFor } from "../docs/ticket.mjs";

const example = JSON.parse(readFileSync(new URL("../examples/parcel-ticket.json", import.meta.url), "utf8"));
const result = { route: "operator", lang: "ru", reason: "individual", revision: "2026.12" };

test("the documented ticket is reproducible and omits the original question", () => {
  const full = { ...result, question: "buyer@example.test", account: "123456", excerpt: "private" };
  const ticket = ticketFor(full, example.request_id, example.summary);
  assert.deepEqual(ticket, example);
  assert.equal(Object.isFrozen(ticket), true);
  assert.deepEqual(ticketFor(full, example.request_id, "  " + example.summary + "\n"), ticket);
});

test("notes must be brief and free of obvious account or contact details", () => {
  for (const note of ["", "short", "я".repeat(241), "Позвонить +7 900 000 00 00", "Ask buyer@example.test",
    "Посмотреть https://example.test", "Проверить №１２３４５", "Проверить t.me/example", "Удалить \u200bзнак"]) {
    assert.throws(() => ticketFor(result, example.request_id, note), /length|details/);
  }
  const message = ticketFor(result, example.request_id, "  Нужно\nуточнить   вопрос ");
  assert.equal(message.summary, "Нужно уточнить вопрос");
});

test("acknowledged questions, unsupported reasons and malformed identifiers are rejected", () => {
  for (const change of [{ route: "answer" }, { reason: "new" }, { lang: "fr" }, { revision: "2026.13" }]) {
    assert.throws(() => ticketFor({ ...result, ...change }, example.request_id, example.summary), /record/);
  }
  assert.throws(() => ticketFor(result, "no-id", example.summary), /record/);
  assert.equal(ticketFor({ ...result, lang: "en", reason: "unknown" }, example.request_id, "Check the warranty.").language, "en");
});
