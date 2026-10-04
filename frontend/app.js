// The backend URL can be overridden with ?api=http://host:port
const API = new URLSearchParams(location.search).get("api") 
  || (location.protocol === "file:" || location.port === "5500" ? "http://127.0.0.1:8000/api" : "/api");

const SUBJECTS = [
  ["Mathematics", "🔢"], ["Natural sciences", "🧪"], ["Computer science and technology", "💻"],
  ["Engineering", "⚙️"], ["Health and medicine", "🩺"], ["History", "🏛️"],
  ["Geography and environment", "🌍"], ["Social sciences", "🧠"], ["Business and economics", "📈"],
  ["Law", "⚖️"], ["Languages", "🌐"], ["Literature", "📚"], ["Arts and music", "🎨"],
  ["Other / general", "✨"],
];

const $ = (id) => document.getElementById(id);
const state = { subject: null, pack: null };

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

async function api(path, options) {
  let response;
  try {
    response = await fetch(API + path, options);
  } catch {
    throw new Error("Can't reach the backend. Is it running on " + API + "?");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "Request failed (" + response.status + ")");
  }
  return response.status === 204 ? null : response.json();
}

// --- Subjects ---------------------------------------------------------
function renderSubjects() {
  const box = $("subjects");
  box.replaceChildren(...SUBJECTS.map(([name, icon]) => {
    const button = el("button", { type: "button", textContent: `${icon}  ${name}` });
    if (name === state.subject) button.classList.add("selected");
    button.onclick = () => { state.subject = name; renderSubjects(); };
    return button;
  }));
  $("custom-subject").hidden = state.subject !== "Other / general";
}

function currentSubject() {
  return state.subject === "Other / general"
    ? $("custom-subject").value.trim()
    : state.subject;
}

// --- Create pack ------------------------------------------------------
$("pack-form").onsubmit = async (event) => {
  event.preventDefault();
  const error = $("form-error");
  error.textContent = "";
  const subject = currentSubject();
  if (!subject) { error.textContent = "Choose a subject area first."; return; }
  const data = new FormData(event.target);
  data.set("subject", subject);
  if (!data.get("file")?.name) data.delete("file");
  try {
    openPack(await api("/packs", { method: "POST", body: data }));
    loadLibrary();
  } catch (e) {
    error.textContent = e.message;
  }
};

// --- Pack view --------------------------------------------------------
function openPack(pack) {
  state.pack = pack;
  $("pack-section").hidden = false;
  $("pack-meta").textContent = `${pack.subject}  ·  ${pack.topic}`;
  $("guide-text").textContent = pack.guide;
  $("tab-quiz").replaceChildren(quizStart());
  $("tab-cards").replaceChildren(cardsStart());
  showTab("guide");
  loadProgress();
  $("pack-section").scrollIntoView({ behavior: "smooth" });
}

function showTab(name) {
  for (const button of document.querySelectorAll(".tabs button"))
    button.classList.toggle("active", button.dataset.tab === name);
  for (const id of ["guide", "quiz", "cards"]) $("tab-" + id).hidden = id !== name;
}
document.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.tab)));

$("download").onclick = () => {
  const { subject, topic, guide } = state.pack;
  const slug = (s) => s.toLowerCase().replace(/[^\w-]+/g, "_").replace(/^_|_$/g, "");
  const link = el("a", {
    href: URL.createObjectURL(new Blob([guide], { type: "text/plain" })),
    download: `${slug(subject)}_${slug(topic) || "study_guide"}_study_guide.txt`,
  });
  link.click();
  URL.revokeObjectURL(link.href);
};

async function loadProgress() {
  const box = $("progress");
  try {
    const p = await api(`/packs/${state.pack.id}/progress`);
    const quiz = p.quiz_best === null
      ? "No quizzes taken yet."
      : `Best quiz: ${Math.round(p.quiz_best * 100)}% (${p.quiz_attempts.length} recent attempt${p.quiz_attempts.length === 1 ? "" : "s"}).`;
    box.textContent = `📈 ${quiz} Flashcards: ${p.cards_reviewed}/${p.cards_total} studied, ${p.cards_due} due now.`;
  } catch { box.textContent = ""; }
}

// --- Quiz -------------------------------------------------------------
function quizStart() {
  const box = el("div");
  const message = el("p", { className: "error" });
  const button = el("button", { className: "primary", textContent: "Start a 5-question quiz" });
  button.onclick = async () => {
    try {
      const { questions } = await api(`/packs/${state.pack.id}/quiz`, { method: "POST" });
      box.replaceChildren(quizForm(questions));
    } catch (e) { message.textContent = e.message; }
  };
  box.append(el("p", {}, "Test your understanding with five multiple-choice questions."), button, message);
  return box;
}

function quizForm(questions) {
  const form = el("form");
  const result = el("p");
  questions.forEach((q, i) => {
    const group = el("div", { className: "question" },
      el("strong", {}, `${i + 1}. Complete this key point: ${q.question} _____`));
    q.choices.forEach((choice) => {
      const radio = el("input", { type: "radio", name: "q" + i, value: choice });
      group.append(el("label", {}, radio, " " + choice));
    });
    form.append(group);
  });
  form.append(el("button", { className: "primary", textContent: "Check answers" }), result);
  form.onsubmit = (event) => {
    event.preventDefault();
    const picks = questions.map((_, i) => form.elements["q" + i].value);
    if (picks.some((p) => !p)) { result.textContent = "Choose an answer for all five questions first."; return; }
    const right = picks.filter((p, i) => p === questions[i].answer).length;
    api(`/packs/${state.pack.id}/quiz/attempts`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ score: right, total: questions.length }),
    }).then(loadProgress, () => {});
    result.replaceChildren(el("strong", {}, `Your score: ${right}/${questions.length}`),
      ...picks.map((p, i) => el("div", { className: p === questions[i].answer ? "ok" : "bad",
        textContent: p === questions[i].answer
          ? `${i + 1}. Correct!` : `${i + 1}. The correct answer is: ${questions[i].answer}` })));
  };
  return form;
}

// --- Flashcards -------------------------------------------------------
function cardsStart() {
  const box = el("div");
  const message = el("p", { className: "error" });
  const button = el("button", { className: "primary", textContent: "Start flashcards" });
  button.onclick = async () => {
    try {
      const { due } = await api(`/packs/${state.pack.id}/flashcards`);
      reviewCards(box, due);
    } catch (e) { message.textContent = e.message; }
  };
  box.append(el("p", {}, "Missed cards return in 10 minutes. Remembered cards return tomorrow, then at longer intervals."),
    button, message);
  return box;
}

function reviewCards(box, deck) {
  let index = 0, remembered = 0;
  const show = () => {
    if (!deck.length) return box.replaceChildren(el("p", {}, "You’re all caught up! Remembered cards will return when they’re due."));
    if (index >= deck.length)
      return box.replaceChildren(el("p", {}, `Review complete! You remembered ${remembered} of ${deck.length} cards.`));
    const card = deck[index];
    const answer = el("div", { className: "flash", hidden: true }, el("b", {}, "Back: "), card.back);
    const grade = (ok) => async () => {
      try {
        await api(`/packs/${state.pack.id}/flashcards/review`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ card_key: card.review_key, remembered: ok }),
        });
      } catch { /* still advance; the review just won't be saved */ }
      if (ok) remembered++;
      index++;
      loadProgress();
      show();
    };
    const buttons = el("div", { hidden: true },
      el("button", { textContent: "I remembered", onclick: grade(true) }), " ",
      el("button", { textContent: "I didn't remember", onclick: grade(false) }));
    const reveal = el("button", { className: "primary", textContent: "Reveal answer" });
    reveal.onclick = () => { answer.hidden = buttons.hidden = false; reveal.hidden = true; };
    box.replaceChildren(el("strong", {}, `Card ${index + 1}/${deck.length}`),
      el("div", { className: "flash" }, el("b", {}, "Front: "), card.front), answer, reveal, buttons);
  };
  show();
}

// --- Library ----------------------------------------------------------
async function loadLibrary() {
  const box = $("library");
  try {
    const packs = await api("/packs");
    if (!packs.length) {
      box.replaceChildren(el("p", { className: "muted" }, "Your library is empty for now. Create a study pack above and it will appear here."));
      return;
    }
    box.replaceChildren(...packs.map((p) => el("div", { className: "card pack" },
      el("div", {}, el("strong", {}, p.topic), `  ·  ${p.subject}`,
        el("div", { className: "muted" }, "Saved " + p.created_at.slice(0, 16).replace("T", " "))),
      el("div", { className: "actions" },
        el("button", { textContent: "Open", onclick: async () => openPack(await api("/packs/" + p.id)) }),
        el("button", { textContent: "Delete", onclick: async () => {
          if (!confirm(`Delete “${p.topic}”?`)) return;
          await api("/packs/" + p.id, { method: "DELETE" });
          if (state.pack?.id === p.id) { state.pack = null; $("pack-section").hidden = true; }
          loadLibrary();
        } })))));
  } catch (e) {
    box.replaceChildren(el("p", { className: "error" }, e.message));
  }
}

renderSubjects();
loadLibrary();
