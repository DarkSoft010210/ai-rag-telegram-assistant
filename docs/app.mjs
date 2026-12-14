import { createDesk, operatorDraft } from "./desk.mjs";
import { ticketFor } from "./ticket.mjs";

const $ = id => document.getElementById(id);
const query = new URLSearchParams(location.search);
const copy = {
  ru: {
    brand:"Посылка", demo:"Демо поддержки магазина", chat:"Чат поддержки", manual:"Справочник",
    reset:"Начать заново", example:"Спросить об этом", close:"Закрыть", send:"Задать вопрос", question:"Ваш вопрос",
    messages:"Сообщения", note:"Демо работает в браузере. Вопросы остаются на устройстве.",
    placeholder:"Напишите вопрос о магазине", empty:"Спросите о доставке, получении заказа, чеке или возврате товара.",
    validate:"Напишите вопрос от 2 до 500 символов.", draft:"Черновик TXT", json:"Для очереди · JSON",
    handoff:"Карточка для оператора", summary:"Суть обращения",
    hint:"Вопрос из чата не копируется. Используйте вымышленный пример без контактов. В файл войдут описание, язык, причина, версия справочника и случайный номер.",
    reasons:{individual:"Индивидуальный случай",unknown:"Нет ответа в справочнике",multiple:"Несколько тем",ambiguous:"Нужно уточнение"},
    download:"Скачать JSON", damage:"Коробка помята. Покупатель просит заменить светильник.",
    length:"Введите от 8 до 240 символов.", details:"Уберите контакты, номера, ссылки и скрытые символы.",
    record:"Не удалось подготовить файл. Откройте демо по HTTPS или на localhost.",
    saved:"Файл подготовлен. Повторное скачивание сохранит тот же номер. Данные не отправлялись.",
    again:"Скачать тот же файл",
    unknown:"В справочнике нет точного ответа. Сохраните вопрос для оператора. В демо он никуда не отправится.",
    individual:"Здесь нужна помощь оператора. Текст вопроса скрыт в черновике, чтобы Вы могли проверить личные данные.",
    multiple:"Здесь несколько тем. Задайте вопросы по одному или сохраните их для оператора.",
    ambiguous:"Подходят разные разделы справочника. Уточните вопрос или сохраните его для оператора.",
    error:"Справочник не загрузился. Обновите страницу или откройте ссылку на GitHub.",
    shortcuts:["Как вернуть товар?", "Где взять чек?", "Проблема с заказом"],
    prompts:["Как вернуть товар?", "Где взять чек?", "Заказ приехал повреждённым. Что делать?"],
  },
  en: {
    brand:"Parcel", demo:"Shop support demo", chat:"Support chat", manual:"Handbook",
    reset:"Start over", example:"Ask about this", close:"Close", send:"Ask a question", question:"Your question",
    messages:"Messages", note:"This demo runs in your browser. Questions stay on your device.",
    placeholder:"Ask about the shop", empty:"Ask about delivery, pickup, receipts or returns.",
    validate:"Use 2 to 500 characters.", draft:"Text draft", json:"Queue ticket · JSON",
    handoff:"Operator ticket", summary:"Short summary",
    hint:"The chat message stays out of the file. Use a fictional example without contact details. The file contains this note, language, reason, handbook version and a random ID.",
    reasons:{individual:"Individual issue",unknown:"No matching article",multiple:"Multiple topics",ambiguous:"Clarification needed"},
    download:"Download JSON", damage:"The box was dented. The customer would like a replacement lamp.",
    length:"Enter 8 to 240 characters.", details:"Remove contact details, numbers, links and hidden characters.",
    record:"The file could not be prepared. Use HTTPS or localhost.",
    saved:"File ready. Downloading it again keeps the same ID. Nothing has been sent.",
    again:"Download the same file",
    unknown:"I couldn’t find this in the handbook. Save a draft for an operator to review. This demo sends nothing.",
    individual:"An operator should check this. The draft omits your question so you can review any personal details first.",
    multiple:"I found more than one topic. Ask one question at a time or save them for an operator.",
    ambiguous:"More than one section might apply. Rephrase your question or save it for an operator.",
    error:"The handbook didn’t load. Refresh the page or open the source on GitHub.",
    shortcuts:["How do I return an item?", "Find my receipt", "Report a problem"],
    prompts:["How do I return an item?", "Where is my receipt?", "My order arrived damaged. What can I do?"],
  },
};
let lang = query.get("lang") === "en" ? "en" : "ru";
const t = key => copy[lang][key];
const manual = $("manual");
const desktop = matchMedia("(min-width:861px)");
function adjust() {
  manual.open = desktop.matches;
  manual.querySelector("summary").tabIndex = desktop.matches ? -1 : 0;
}
desktop.addEventListener("change", adjust);
adjust();
const timeline = $("timeline");
const input = $("question");
const historyRows = [];
let book, resolve, selected;
function node(tag, className, value) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (value) item.textContent = value;
  return item;
}

function download(content, name, mime) {
  const file = new Blob([content], {type:mime+";charset=utf-8"});
  const link = node("a");
  link.download = name;
  link.href = URL.createObjectURL(file);
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}

function showTicket(row, result) {
  const note = $("summary");
  function displayState() {
    const saved = row.ticket;
    const language = saved?.language ?? result.lang;
    $("ticket-info").textContent = [t("reasons")[result.reason], language.toUpperCase(), result.revision].join(" · ");
    note.value = saved?.summary ?? (row.quick === 2 ? t("damage") : "");
    note.readOnly = Boolean(saved);
    $("issue").textContent = saved ? t("saved") : "";
    $("save-ticket").textContent = t(saved ? "again" : "download");
  }
  displayState();
  $("save-ticket").onclick = () => {
    try {
      row.ticket ??= ticketFor(result, crypto.randomUUID(), note.value);
      download(JSON.stringify(row.ticket, null, 2) + "\n", "parcel-" + row.ticket.request_id + ".json", "application/json");
      displayState();
    } catch (error) {
      const problem = ["length", "details"].includes(error.message) ? error.message : "record";
      $("issue").textContent = t(problem);
      note.focus();
    }
  };
  $("ticket").showModal();
  if (note.readOnly) $("save-ticket").focus();
  else note.focus();
}

function showArticle(article) {
  selected = article;
  $("section").textContent = t("manual") + " · § " + article.section + " · " + book.revision;
  for (const [id, key] of [["title","title"],["passage","answer"],["detail","detail"]]) {
    $(id).textContent = article[lang][key];
  }
  $("article").showModal();
}

function renderTurn(row) {
  const question = row.id ? book.articles.find(a => a.id === row.id)[lang].examples[0]
    : row.quick != null ? t("prompts")[row.quick] : row.question;
  const result = resolve(question, lang);
  const turn = node("div", "turn");
  const user = node("div", "question", question);
  user.dir = "auto";
  const label = node("div", "bot", t("brand"));
  const avatar = node("img");
  avatar.src = "./mark.svg";
  avatar.alt = "";
  label.prepend(avatar);
  const response = node("div","response");
  response.append(node("p", null, result.answer || t(result.reason)));
  if (result.route === "answer") {
    const source = result.source;
    const link = node("button","source","§ " + source.section + " · " + source.title);
    link.setAttribute("aria-haspopup", "dialog");
    link.onclick = () => showArticle(book.articles.find(a => a.id === source.id));
    response.append(link);
  } else {
    const actions = node("div","drafts");
    const draft = node("button","choice",t("draft"));
    draft.onclick = () => download(operatorDraft(question, result, t(result.reason)), "parcel-support-" + lang + ".txt", "text/plain");
    const queue = node("button","choice queue",t("json"));
    queue.setAttribute("aria-haspopup", "dialog");
    queue.onclick = () => showTicket(row, result);
    actions.append(draft, queue);
    response.append(actions);
  }
  turn.append(user, label, response);
  timeline.append(turn);
  for (const button of $("topics").children) {
    button.classList.toggle("active", button.dataset.id === result.source?.id);
  }
}

function resize() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight,120) + "px";
  $("send").disabled = input.value.trim().length === 0;
}

function ask(row) {
  if (!historyRows.length) timeline.replaceChildren();
  historyRows.push(row);
  if (historyRows.length > 20) {
    historyRows.shift();
    timeline.firstElementChild.remove();
  }
  renderTurn(row);
  input.value = "";
  resize();
  $("note").textContent = t("note");
  timeline.scrollTop = timeline.scrollHeight;
  if (!desktop.matches && timeline.getBoundingClientRect().top < 0) timeline.scrollIntoView({block:"start"});
}

function render() {
  document.documentElement.lang = lang;
  document.title = t("brand") + " · " + t("demo");
  for (const item of document.querySelectorAll("[data-copy]")) item.textContent = t(item.dataset.copy);
  for (const btn of document.querySelectorAll("[data-lang]")) btn.setAttribute("aria-pressed", btn.dataset.lang === lang);
  for (const id of ["send","close","question"]) $(id).setAttribute("aria-label",t(id));
  $("leave").setAttribute("aria-label", t("close"));
  $("topics").setAttribute("aria-label", t("manual"));
  timeline.setAttribute("aria-label", t("messages"));
  input.placeholder = t("placeholder");
  $("note").textContent = t("note");
  $("topics").replaceChildren(...book.articles.map(article => {
    const button = node("button");
    button.dataset.id = article.id;
    button.setAttribute("aria-haspopup","dialog");
    button.append(node("span","number",article.section), node("span",null,article[lang].title));
    button.onclick = () => showArticle(article);
    return button;
  }));
  $("quick").replaceChildren(...t("shortcuts").map((title, quick) => {
    const button = node("button",null,title);
    button.type = "button";
    button.onclick = () => ask({ quick });
    return button;
  }));
  timeline.replaceChildren();
  if (!historyRows.length) timeline.append(node("p","empty",t("empty")));
  historyRows.forEach(renderTurn);
  timeline.scrollTop = timeline.scrollHeight;
  resize();
}

async function init() {
  async function get(name) {
    const response = await fetch("./" + name + ".json");
    if (!response.ok) throw new Error("Cannot load handbook");
    return response.json();
  }
  const [handbook, index] = await Promise.all([get("handbook"), get("weights")]);
  book = handbook;
  resolve = createDesk(book, index);
  const topic = book.articles.find(a => a.id === query.get("topic"))?.id ?? "storage";
  historyRows.push(query.get("topic") === "problem" ? { quick: 2 } : { id: topic });
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.onclick = () => {
      lang = button.dataset.lang;
      const url = new URL(location.href);
      url.searchParams.set("lang", lang);
      window.history.replaceState(null,"",url);
      render();
    };
  }
  $("close").onclick = () => $("article").close();
  $("leave").onclick = () => $("ticket").close();
  $("ticket").onclose = () => {
    $("summary").value = "";
    $("issue").textContent = "";
    $("save-ticket").onclick = null;
  };
  $("example").onclick = () => {
    $("article").close();
    if (!desktop.matches) manual.open = false;
    ask({id:selected.id});
  };
  $("restart").onclick = () => {
    historyRows.length = 0;
    input.value = "";
    render();
    input.focus();
  };
  $("composer").onsubmit = event => {
    event.preventDefault();
    const question = input.value.trim();
    if (Array.from(question).length < 2) {
      $("note").textContent = t("validate");
      input.focus();
      return;
    }
    ask({ question });
  };
  input.addEventListener("input",resize);
  input.addEventListener("keydown",event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      $("composer").requestSubmit();
    }
  });
  input.disabled = false;
  render();
}

init().catch(() => { $("note").textContent = t("error"); });
