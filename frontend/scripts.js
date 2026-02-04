const API_BASE = "http://localhost:5000/api";

const studentInput = document.getElementById("studentInput");
const sectionSelect = document.getElementById("sectionSelect");
const startBtn = document.getElementById("startBtn");

const quizSection = document.getElementById("quiz");
const questionText = document.getElementById("questionText");
const answersForm = document.getElementById("answersForm");
const submitBtn = document.getElementById("submitBtn");
const feedback = document.getElementById("feedback");
const nextBtn = document.getElementById("nextBtn");

let currentSectionId = null;
let currentQuestionId = null;
let studentIdentifier = null;

function fromLS(key) { try { return localStorage.getItem(key); } catch { return null; } }
function toLS(key, val) { try { localStorage.setItem(key, val); } catch {} }

async function loadSections() {
  const res = await fetch(`${API_BASE}/sections`);
  const data = await res.json();
  sectionSelect.innerHTML = data.map(s => `<option value="${s.id}">${s.order_index}. ${s.name}</option>`).join("");
}

async function loadQuestion() {
  feedback.className = "feedback";
  feedback.textContent = "";
  answersForm.innerHTML = "";
  submitBtn.disabled = false;
  nextBtn.classList.add("hidden");

  const res = await fetch(`${API_BASE}/sections/${currentSectionId}/question`);
  if (!res.ok) {
    questionText.textContent = "V této sekci nejsou žádné otázky.";
    submitBtn.disabled = true;
    return;
  }
  const q = await res.json();
  currentQuestionId = q.id;
  questionText.textContent = q.question_text;

  const wrapper = document.createElement("div");
  wrapper.className = "answers";
  q.choices.forEach(ch => {
    const id = `ans_${ch.key}`;
    const div = document.createElement("label");
    div.className = "answer";
    div.htmlFor = id;
    div.innerHTML = `
      <input type="radio" name="answer" id="${id}" value="${ch.key}" />
      <strong>${ch.key}.</strong> ${ch.text}
    `;
    wrapper.appendChild(div);
  });
  answersForm.appendChild(wrapper);
}

async function submitAnswer() {
  const selected = new FormData(answersForm).get("answer");
  if (!selected) {
    alert("Vyber jednu z možností A/B/C/D.");
    return;
  }
  submitBtn.disabled = true;

  const res = await fetch(`${API_BASE}/questions/${currentQuestionId}/answer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ selected, student: studentIdentifier }),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.detail || "Došlo k chybě.");
    submitBtn.disabled = false;
    return;
  }

  const cls = data.correct ? "ok" : "bad";
  let msg = data.correct ? "Správně! ✅" : "Špatně. ❌";
  msg += `\nSprávná odpověď: ${data.correct_option}\n\nVysvětlení: ${data.explanation}`;

  feedback.className = `feedback ${cls}`;
  feedback.textContent = msg;
  nextBtn.classList.remove("hidden");
}

startBtn.addEventListener("click", () => {
  const id = studentInput.value.trim();
  if (!id) {
    alert("Zadej prosím své jméno nebo e-mail.");
    return;
  }
  studentIdentifier = id;
  toLS("studentIdentifier", id);
  currentSectionId = sectionSelect.value;

  document.getElementById("setup").classList.add("hidden");
  quizSection.classList.remove("hidden");
  loadQuestion();
});

submitBtn.addEventListener("click", () => { submitAnswer(); });
nextBtn.addEventListener("click", () => loadQuestion());

(function init() {
  const saved = fromLS("studentIdentifier");
  if (saved) {
    studentInput.value = saved;
  }
  loadSections();
})();
``