// The backend URL can be overridden with ?api=http://host:port/api
const API = new URLSearchParams(location.search).get("api")
  || (location.protocol === "file:" || location.port === "5500" ? "http://127.0.0.1:8000/api" : "/api");

const SUBJECTS = [
  ["Mathematics", "🔢"], ["Natural sciences", "🧪"], ["Computer science and technology", "💻"],
  ["Engineering", "⚙️"], ["Health and medicine", "🩺"], ["History", "🏛️"],
  ["Geography and environment", "🌍"], ["Social sciences", "🧠"], ["Business and economics", "📈"],
  ["Law", "⚖️"], ["Languages", "🌐"], ["Literature", "📚"], ["Arts and music", "🎨"],
  ["Other / general", "✨"],
];

const TOPICS = {
  "Mathematics": ["Algebra", "Geometry", "Trigonometry", "Calculus", "Statistics", "Probability", "Linear algebra", "Number theory"],
  "Natural sciences": ["Photosynthesis", "Cell biology", "Genetics", "Chemical reactions", "Periodic table", "Newton's laws", "Electricity", "Ecosystems"],
  "Computer science and technology": ["Algorithms", "Data structures", "Databases", "Networking", "Operating systems", "Web development", "Machine learning", "Cybersecurity"],
  "Engineering": ["Statics", "Thermodynamics", "Circuits", "Materials", "Fluid mechanics", "Control systems", "Engineering design", "Project management"],
  "Health and medicine": ["Anatomy", "Physiology", "Pharmacology", "Nutrition", "Public health", "Microbiology", "First aid", "Mental health"],
  "History": ["Ancient Rome", "Ancient Egypt", "The Middle Ages", "The Renaissance", "Industrial Revolution", "World War I", "World War II", "The Cold War"],
  "Geography and environment": ["Climate change", "Plate tectonics", "Water cycle", "Population", "Urbanization", "Biodiversity", "Renewable energy", "Map skills"],
  "Social sciences": ["Psychology basics", "Sociology", "Political systems", "Research methods", "Anthropology", "Human development", "Social influence", "Cognitive biases"],
  "Business and economics": ["Supply and demand", "Accounting basics", "Marketing", "Inflation", "Entrepreneurship", "Financial statements", "Microeconomics", "Macroeconomics"],
  "Law": ["Contract law", "Criminal law", "Constitutional law", "Tort law", "Property law", "Legal systems", "Human rights", "Evidence"],
  "Languages": ["Grammar", "Vocabulary", "Verb tenses", "Pronunciation", "Common phrases", "Reading comprehension", "Writing", "Translation"],
  "Literature": ["Poetry analysis", "Shakespeare", "The novel", "Literary devices", "Themes and symbols", "Character analysis", "Essay writing", "Drama"],
  "Arts and music": ["Music theory", "Art history", "Color theory", "Composition", "Film studies", "Design principles", "Instruments", "Famous artists"],
};

const $ = (id) => document.getElementById(id);
const state = { subject: null, pack: null, packs: [], aiEnabled: false, cardSession: null };

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

async function request(path, options) {
  let response;
  try {
    response = await fetch(API + path, options);
  } catch {
    throw new Error("Can't reach the backend. Is it running?");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Request failed (" + response.status + ")");
  }
  return response;
}
const api = async (path, options) => {
  const response = await request(path, options);
  return response.status === 204 ? null : response.json();
};
const post = (path, body) => api(path, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

let toastTimer;
function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (box.hidden = true), 3000);
}

async function withBusy(button, label, task) {
  const original = button.textContent;
  button.disabled = true;
  button.replaceChildren(el("span", { className: "spinner" }), label);
  try { return await task(); }
  finally { button.disabled = false; button.textContent = original; }
}

// --- Status -----------------------------------------------------------
async function loadStatus() {
  try {
    state.aiEnabled = (await api("/status")).ai_enabled;
  } catch { state.aiEnabled = false; }
  const badge = $("ai-badge"), toggle = $("use-ai");
  badge.textContent = state.aiEnabled ? "✨ AI enabled" : "Basic mode";
  badge.classList.toggle("on", state.aiEnabled);
  toggle.disabled = !state.aiEnabled;
  toggle.checked = state.aiEnabled;
  $("ai-hint").textContent = state.aiEnabled ? ""
    : "AI is off. Set the ANTHROPIC_API_KEY environment variable and restart the backend to turn it on.";
}

// --- Subjects ---------------------------------------------------------
function renderSubjects() {
  $("subjects").replaceChildren(...SUBJECTS.map(([name, icon]) => {
    const chip = el("button", { type: "button", className: "chip", textContent: `${icon} ${name}` });
    chip.setAttribute("role", "radio");
    chip.setAttribute("aria-checked", String(name === state.subject));
    chip.onclick = () => { state.subject = name; renderSubjects(); if (name === "Other / general") $("custom-subject").focus(); };
    return chip;
  }));
  $("custom-subject").hidden = state.subject !== "Other / general";
  renderTopicPicker();
}

function renderTopicPicker() {
  const topics = TOPICS[state.subject];
  const picker = $("topic-picker");
  picker.hidden = !topics;
  if (!topics) return;
  $("picker-subject").textContent = state.subject.toLowerCase();
  const current = form.elements.topic.value.trim().toLowerCase();
  $("topic-chips").replaceChildren(...topics.map((topic) => {
    const chip = el("button", { type: "button", className: "chip", textContent: topic });
    chip.setAttribute("role", "radio");
    chip.setAttribute("aria-checked", String(topic.toLowerCase() === current));
    chip.onclick = () => {
      form.elements.topic.value = topic;
      renderTopicPicker();
      form.elements.notes.focus();
    };
    return chip;
  }));

  const saved = state.packs.filter((p) => p.subject === state.subject);
  const box = $("subject-packs");
  box.replaceChildren();
  if (saved.length) {
    box.append(el("div", { className: "picker-title" }, `Your saved ${state.subject.toLowerCase()} packs`));
    saved.slice(0, 5).forEach((p) => {
      const row = el("button", { type: "button", className: "mini" }, el("span", {}, p.topic),
        el("span", { className: "hint" }, formatDate(p.created_at)));
      row.onclick = async () => { try { openPack(await api("/packs/" + p.id)); } catch (e) { toast(e.message); } };
      box.append(row);
    });
  }
}
const currentSubject = () =>
  state.subject === "Other / general" ? $("custom-subject").value.trim() : state.subject;

// --- Notes input ------------------------------------------------------
const form = $("pack-form");
form.elements.topic.oninput = renderTopicPicker;
form.elements.notes.oninput = () => {
  const words = form.elements.notes.value.trim().split(/\s+/).filter(Boolean).length;
  $("notes-count").textContent = `${words} word${words === 1 ? "" : "s"}`;
};

const dropzone = $("dropzone"), fileInput = $("file");
function showFile() {
  const file = fileInput.files[0];
  dropzone.classList.toggle("has-file", !!file);
  $("drop-title").textContent = file ? `📄 ${file.name}` : "Drop a Word (.docx) or PDF file here";
  $("drop-sub").textContent = file ? "Click to choose a different file" : "or click to browse · text-based PDFs only";
}
dropzone.onclick = () => fileInput.click();
dropzone.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); } };
fileInput.onchange = showFile;
dropzone.ondragover = (e) => { e.preventDefault(); dropzone.classList.add("over"); };
dropzone.ondragleave = () => dropzone.classList.remove("over");
dropzone.ondrop = (e) => {
  e.preventDefault();
  dropzone.classList.remove("over");
  if (e.dataTransfer.files.length) { fileInput.files = e.dataTransfer.files; showFile(); }
};

// --- Create pack ------------------------------------------------------
form.onsubmit = async (event) => {
  event.preventDefault();
  const error = $("form-error");
  error.textContent = "";
  const subject = currentSubject();
  const file = fileInput.files[0];
  if (!subject) return (error.textContent = "Choose a subject first.");
  if (!form.elements.topic.value.trim()) return (error.textContent = "Enter a topic first.");
  if (!file && !form.elements.notes.value.trim()) return (error.textContent = "Paste some notes or choose a file first.");
  if (file && form.elements.notes.value.trim()) return (error.textContent = "Use pasted notes or a file, not both.");

  const data = new FormData();
  data.set("subject", subject);
  data.set("topic", form.elements.topic.value.trim());
  data.set("notes", form.elements.notes.value);
  data.set("use_ai", String($("use-ai").checked));
  if (file) data.set("file", file);
  try {
    const pack = await withBusy($("submit"), "Creating your pack…",
      () => api("/packs", { method: "POST", body: data }));
    form.elements.topic.value = "";
    form.elements.notes.value = "";
    fileInput.value = "";
    showFile();
    form.elements.notes.oninput();
    toast("Study pack created ✅");
    await loadLibrary();
    openPack(pack);
  } catch (e) {
    error.textContent = e.message;
  }
};

// --- Pack view --------------------------------------------------------
function renderGuide(text) {
  const box = $("guide-text");
  box.replaceChildren();
  let list = null;
  text.split("\n").forEach((raw, i) => {
    const line = raw.trim();
    if (!line) { list = null; return; }
    const bullet = line.match(/^[-*•]\s+(.*)/);
    if (bullet) {
      if (!list) box.append((list = el("ul")));
      list.append(el("li", {}, bullet[1]));
      return;
    }
    list = null;
    const heading = line.endsWith(":") || (line === line.toUpperCase() && /[A-Z]/.test(line)) || i === 0;
    box.append(heading ? el("h3", {}, line.replace(/:$/, "")) : el("p", {}, line));
  });
}

const editForm = $("edit-form");
$("edit-pack").onclick = () => {
  editForm.elements.topic.value = state.pack.topic;
  editForm.elements.notes.value = state.pack.notes;
  $("edit-error").textContent = "";
  editForm.hidden = !editForm.hidden;
  if (!editForm.hidden) editForm.elements.notes.focus();
};
$("cancel-edit").onclick = () => (editForm.hidden = true);
editForm.onsubmit = async (event) => {
  event.preventDefault();
  const topic = editForm.elements.topic.value.trim(), notes = editForm.elements.notes.value.trim();
  const error = $("edit-error");
  if (!topic) return (error.textContent = "Enter a topic first.");
  if (!notes) return (error.textContent = "Notes can't be empty.");
  try {
    const pack = await withBusy($("save-edit"), "Regenerating…", () =>
      api("/packs/" + state.pack.id, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic, notes }),
      }));
    toast("Pack updated ✅");
    await loadLibrary();
    openPack(pack);
  } catch (e) { error.textContent = e.message; }
};

function openPack(pack) {
  state.pack = pack;
  editForm.hidden = true;
  state.cardSession = null;
  $("pack-section").hidden = false;
  $("pack-warning").hidden = !pack.warning;
  $("pack-warning").textContent = "⚠️ " + (pack.warning || "");
  $("pack-title").textContent = pack.topic;
  $("pack-meta").textContent = `${pack.subject} · saved ${formatDate(pack.created_at)}${pack.use_ai ? " · ✨ AI" : ""}`;
  renderGuide(pack.guide);
  $("tab-quiz").replaceChildren(quizStart());
  $("tab-cards").replaceChildren(cardsStart());
  showTab("guide");
  loadProgress();
  renderLibrary();
  $("pack-section").scrollIntoView({ behavior: "smooth", block: "start" });
}

function showTab(name) {
  for (const button of document.querySelectorAll(".tabs button")) {
    const active = button.dataset.tab === name;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", String(active));
  }
  for (const id of ["guide", "summary", "quiz", "cards"]) $("tab-" + id).hidden = id !== name;
  if (name === "summary") loadSummary();
}
document.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.tab)));

const slug = (s) => s.toLowerCase().replace(/[^\w-]+/g, "_").replace(/^_|_$/g, "");
function saveBlob(blob, name) {
  const link = el("a", { href: URL.createObjectURL(blob), download: name });
  link.click();
  URL.revokeObjectURL(link.href);
}
$("download").onclick = async () => {
  try {
    const blob = await (await request(`/packs/${state.pack.id}/guide.pdf`)).blob();
    saveBlob(blob, `${slug(state.pack.subject)}_${slug(state.pack.topic) || "study_guide"}_study_guide.pdf`);
  } catch (e) { toast(e.message); }
};
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText(state.pack.guide); toast("Copied to clipboard 📋"); }
  catch { toast("Couldn't copy — use Download instead."); }
};

async function loadSummary() {
  const box = $("summary-text");
  const pack = state.pack;
  box.replaceChildren(el("p", { className: "hint" }, "Summarising…"));
  try {
    const { points } = await api(`/packs/${pack.id}/summary`);
    if (state.pack !== pack) return;
    box.replaceChildren(points.length
      ? el("ul", {}, ...points.map((p) => el("li", {}, p)))
      : el("p", { className: "hint" }, "There isn't enough text to summarise yet."));
  } catch (e) { box.replaceChildren(el("p", { className: "error" }, e.message)); }
}
$("summary-pdf").onclick = async () => {
  try {
    const blob = await (await request(`/packs/${state.pack.id}/summary.pdf`)).blob();
    saveBlob(blob, `${slug(state.pack.topic) || "summary"}_summary.pdf`);
  } catch (e) { toast(e.message); }
};

async function loadProgress() {
  const box = $("stats");
  try {
    const p = await api(`/packs/${state.pack.id}/progress`);
    const stat = (value, label) => el("div", { className: "stat" }, el("b", {}, value), el("span", {}, label));
    box.replaceChildren(
      stat(p.quiz_best === null ? "—" : Math.round(p.quiz_best * 100) + "%", "Best quiz score"),
      stat(`${p.cards_reviewed}/${p.cards_total}`, "Cards studied"),
      stat(String(p.cards_due), "Cards due now"),
    );
  } catch { box.replaceChildren(); }
}

// --- Quiz -------------------------------------------------------------
function quizStart() {
  const box = el("div");
  const message = el("p", { className: "error" });
  const button = el("button", { className: "btn primary", type: "button", textContent: "Start 5-question quiz" });
  button.onclick = async () => {
    message.textContent = "";
    try {
      const { questions } = await withBusy(button, "Preparing…", () => api(`/packs/${state.pack.id}/quiz`, { method: "POST" }));
      box.replaceChildren(quizForm(questions));
    } catch (e) { message.textContent = e.message; }
  };
  box.append(el("p", {}, "Test your understanding with multiple-choice questions."), button, message);
  return box;
}

function quizForm(questions) {
  const wrap = el("form");
  const result = el("div");
  const groups = questions.map((q, i) => {
    const options = q.choices.map((choice) => {
      const radio = el("input", { type: "radio", name: "q" + i, value: choice });
      return { choice, label: el("label", { className: "option" }, radio, choice) };
    });
    wrap.append(el("div", { className: "question" },
      el("div", { className: "q" }, `${i + 1}. ${q.question}`), ...options.map((o) => o.label)));
    return options;
  });
  const submit = el("button", { className: "btn primary", textContent: "Check answers" });
  wrap.append(submit, result);
  wrap.onsubmit = async (event) => {
    event.preventDefault();
    const picks = questions.map((_, i) => wrap.elements["q" + i].value);
    if (picks.some((p) => !p)) { result.replaceChildren(el("p", { className: "error" }, "Answer every question first.")); return; }
    groups.forEach((options, i) => options.forEach(({ choice, label }) => {
      label.querySelector("input").disabled = true;
      if (choice === questions[i].answer) label.classList.add("right");
      else if (choice === picks[i]) label.classList.add("wrong");
    }));
    const right = picks.filter((p, i) => p === questions[i].answer).length;
    submit.hidden = true;
    const retake = el("button", { className: "btn", type: "button", textContent: "Try new questions" });
    retake.onclick = () => $("tab-quiz").replaceChildren(quizStart());
    result.replaceChildren(el("div", { className: "score" }, `Your score: ${right}/${questions.length}`), retake);
    const missed = questions.filter((q, i) => picks[i] !== q.answer).map((q) => ({
      front: q.question,
      back: q.question.includes("_____")
        ? q.question.replace("_____", q.answer).replace(/^Fill in the blank:\s*/, "")
        : q.answer,
    }));
    try {
      await post(`/packs/${state.pack.id}/quiz/attempts`, { score: right, total: questions.length, missed });
      if (missed.length) result.append(el("p", { className: "hint" },
        `📌 ${missed.length} missed question${missed.length === 1 ? " was" : "s were"} added to your flashcards.`));
      loadProgress();
    } catch {}
  };
  return wrap;
}

// --- Flashcards -------------------------------------------------------
function cardsStart() {
  const box = el("div");
  const message = el("p", { className: "error" });
  const button = el("button", { className: "btn primary", type: "button", textContent: "Start flashcards" });
  const exportButton = el("button", { className: "btn", type: "button", textContent: "⬇️ Export CSV (Anki)" });
  exportButton.onclick = async () => {
    try {
      const blob = await (await request(`/packs/${state.pack.id}/flashcards/export`)).blob();
      saveBlob(blob, `${slug(state.pack.topic) || "flashcards"}_flashcards.csv`);
    } catch (e) { toast(e.message); }
  };
  button.onclick = async () => {
    message.textContent = "";
    try {
      const { due } = await withBusy(button, "Loading…", () => api(`/packs/${state.pack.id}/flashcards`));
      reviewCards(box, due);
    } catch (e) { message.textContent = e.message; }
  };
  box.append(
    el("p", {}, "Missed cards return in 10 minutes. Remembered cards come back tomorrow, then at longer intervals."),
    el("div", { className: "row" }, button, exportButton), message);
  return box;
}

function reviewCards(box, deck) {
  let index = 0, remembered = 0, revealed = false;
  const finish = (message) => {
    state.cardSession = null;
    box.replaceChildren(el("div", { className: "score" }, message),
      el("button", { className: "btn", type: "button", textContent: "Back", onclick: () => box.replaceChildren(cardsStart()) }));
  };
  const render = () => {
    if (!deck.length) return finish("🎉 You're all caught up! Cards will return when they're due.");
    if (index >= deck.length) return finish(`🎉 Done! You remembered ${remembered} of ${deck.length} cards.`);
    const card = deck[index];
    revealed = false;
    const face = el("div", { className: "flash" }, el("div", {}, el("small", {}, "QUESTION"), card.front));
    const action = el("div");
    const flip = () => {
      revealed = true;
      face.className = "flash back";
      face.replaceChildren(el("div", {}, el("small", {}, "ANSWER"), card.back));
      action.replaceChildren(el("div", { className: "grade" },
        el("button", { className: "btn", type: "button", textContent: "✗ Didn't remember (1)", onclick: () => grade(false) }),
        el("button", { className: "btn primary", type: "button", textContent: "✓ Remembered (2)", onclick: () => grade(true) })));
    };
    const grade = async (ok) => {
      try { await post(`/packs/${state.pack.id}/flashcards/review`, { card_key: card.review_key, remembered: ok }); }
      catch { toast("Couldn't save that review."); }
      if (ok) remembered++;
      index++;
      loadProgress();
      render();
    };
    action.append(el("button", { className: "btn primary big", type: "button", textContent: "Show answer (Space)", onclick: flip }));
    state.cardSession = { flip: () => !revealed && flip(), grade: (ok) => revealed && grade(ok) };
    box.replaceChildren(
      el("div", { className: "hint" }, `Card ${index + 1} of ${deck.length}`),
      el("div", { className: "bar" }, el("i", { style: `width:${(index / deck.length) * 100}%` })),
      face, action);
  };
  render();
}

document.addEventListener("keydown", (e) => {
  const session = state.cardSession;
  if (!session || $("tab-cards").hidden || /^(INPUT|TEXTAREA|BUTTON)$/.test(e.target.tagName)) return;
  if (e.key === " " || e.key === "Enter") { e.preventDefault(); session.flip(); }
  else if (e.key === "1") session.grade(false);
  else if (e.key === "2") session.grade(true);
});

// --- Library ----------------------------------------------------------
function formatDate(iso) {
  const date = new Date(iso);
  return isNaN(date) ? iso.slice(0, 10) : date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

async function loadLibrary() {
  try {
    state.packs = await api("/packs");
    renderLibrary();
    renderTopicPicker();
  } catch (e) {
    $("library").replaceChildren(el("p", { className: "error" }, e.message));
  }
}

function renderLibrary() {
  const query = $("search").value.trim().toLowerCase();
  const packs = state.packs.filter((p) => `${p.topic} ${p.subject}`.toLowerCase().includes(query));
  if (!packs.length) {
    $("library").replaceChildren(el("p", { className: "empty" },
      state.packs.length ? "No packs match your search." : "Nothing here yet. Create your first study pack."));
    return;
  }
  $("library").replaceChildren(...packs.map((p) => {
    const row = el("div", { className: "pack" + (state.pack?.id === p.id ? " active" : ""), tabIndex: 0 },
      el("div", {}, el("strong", {}, p.topic),
        el("span", { className: "hint" }, `${p.subject} · ${formatDate(p.created_at)}${p.use_ai ? " · ✨" : ""}`)),
      el("button", { className: "btn ghost", type: "button", title: "Delete", textContent: "🗑" }));
    row.querySelector("button").setAttribute("aria-label", "Delete " + p.topic);
    const open = async () => { try { openPack(await api("/packs/" + p.id)); } catch (e) { toast(e.message); } };
    row.onclick = open;
    row.onkeydown = (e) => { if (e.key === "Enter" && e.target === row) open(); };
    row.querySelector("button").onclick = async (e) => {
      e.stopPropagation();
      if (!confirm(`Delete “${p.topic}” and its progress?`)) return;
      try {
        await api("/packs/" + p.id, { method: "DELETE" });
        if (state.pack?.id === p.id) { state.pack = null; state.cardSession = null; $("pack-section").hidden = true; }
        toast("Pack deleted");
        loadLibrary();
      } catch (err) { toast(err.message); }
    };
    return row;
  }));
}
$("search").oninput = renderLibrary;

renderSubjects();
loadStatus();
loadLibrary();
