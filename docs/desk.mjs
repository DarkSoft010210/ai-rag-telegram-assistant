// Same sparse, binary trigram vectors as src/support.py. No network access here.
const normalize = text => text.normalize("NFKC").toLowerCase().replaceAll("ё", "е");
const words = text => normalize(text).match(/[a-zа-я0-9]+/g) || [];

export function createDesk(book, index) {
  if (book.revision !== index.revision) throw new Error("Index revision mismatch");
  const stop = new Set(book.stop);
  const unseen = Math.max(...Object.values(index.idf));
  const articles = new Map(book.articles.map(article => [article.id, article]));

  function vector(text) {
    const features = new Set();
    for (const word of words(text)) {
      if (stop.has(word)) continue;
      const token = "^" + word + "$";
      for (let i = 0; i + 2 < token.length; i++) features.add(token.slice(i, i + 3));
    }
    const keys = Array.from(features).sort();
    const length = Math.sqrt(keys.reduce((n, k) => n + (index.idf[k] ?? unseen) ** 2, 0)) || 1;
    return new Map(keys.filter(k => Object.hasOwn(index.idf, k)).map(k => [k, index.idf[k] / length]));
  }

  const samples = book.articles.flatMap(a => [...a.ru.examples, ...a.en.examples].map(q => [a.id, vector(q)]));

  function rank(text, candidates) {
    const query = vector(text);
    const best = new Map(book.articles.map(a => [a.id, 0]));
    for (const [id, example] of samples) {
      if (!candidates.has(id)) continue;
      let sum = 0;
      for (const [key, value] of example) sum += value * (query.get(key) || 0);
      best.set(id, Math.max(sum, best.get(id)));
    }
    return [...best].filter(([key]) => candidates.has(key)).sort((a, b) => b[1] - a[1]);
  }

  function matchGroups(text, rules) {
    const padded = " " + words(text).join(" ") + " ";
    return new Set(Object.keys(rules).filter(key =>
      rules[key].every(group => group.some(token => padded.includes(" " + token)))
    ));
  }

  function topics(text) {
    const selected = matchGroups(text, book.matches);
    if (selected.size > 1) selected.delete("shipping");
    if (selected.has("refund")) selected.delete("returns");
    return selected;
  }

  return function resolve(input, lang = "ru") {
    const length = Array.from(input.trim()).length;
    if (length < 2 || length > 500 || !["ru", "en"].includes(lang)) throw new RangeError("Invalid question");
    const text = normalize(input);
    const base = { lang, revision: book.revision };
    const operator = reason => ({ ...base, route: "operator", reason });
    if (/[0-9]{5,}|@|(?:\+?[0-9][ ().-]*){7,}/.test(text) ||
        book.personal.some(term => text.includes(term))) return operator("individual");
    const review = matchGroups(text, book.review);
    if (review.size) return operator(review.has("receipt_correction") || review.has("refund_status") ? "individual" : "unknown");
    const parts = text.split(/\s+(?:и|а|или|and|or)\s+|[?!;,.\n]+/).map(topics).filter(set => set.size);
    const selected = new Set(parts.flatMap(part => [...part]));
    if (selected.size > 1 && parts.length > 1) return operator("multiple");
    const ranking = rank(text, new Set([...topics(text), ...selected]));
    if (!ranking.length || ranking[0][1] < book.min_similarity) return operator("unknown");
    const [id, similarity] = ranking[0];
    if (ranking[1] && similarity - ranking[1][1] < book.min_margin) return operator("ambiguous");
    const entry = articles.get(id);
    const { title, answer, detail } = entry[lang];
    return { ...base, route: "answer", answer, source: { id, title, section: entry.section, detail },
      similarity: Number(Math.min(1, similarity).toFixed(4)) };
  };
}

export function operatorDraft(question, result, reason) {
  if (result.route !== "operator") throw new Error("Only unresolved questions can be exported");
  const ru = result.lang === "ru";
  const displayed = result.reason === "individual"
    ? (ru ? "[Текст скрыт. Проверьте личные данные.]" : "[Text omitted. Check for personal details.]")
    : question.trim();
  return [
    ru ? "Черновик обращения" : "Operator draft", "",
    displayed, "", reason, "",
    (ru ? "Справочник " : "Handbook ") + result.revision,
    ru ? "Никому не отправлено." : "This draft has not been sent.",
  ].join("\n");
}
