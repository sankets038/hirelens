const candidates = [
  {name:"Avery Chen", email:"avery.chen@email.com", role:"Product Designer", company:"Northstar Labs", stage:"Review", score:92, date:"Dec 20", initials:"AC", tone:""},
  {name:"Jordan Patel", email:"jordan.p@email.com", role:"Frontend Engineer", company:"Digital products", stage:"Interview", score:86, date:"Dec 19", initials:"JP", tone:"blue"},
  {name:"Morgan Lee", email:"morgan.lee@email.com", role:"Product Designer", company:"Northstar Labs", stage:"Screened", score:81, date:"Dec 18", initials:"ML", tone:"peach"},
  {name:"Taylor Brooks", email:"taylor.b@email.com", role:"Data Analyst", company:"Fieldwork AI", stage:"Review", score:74, date:"Dec 17", initials:"TB", tone:"green"}
];
const rows = document.querySelector("#candidate-rows");
const search = document.querySelector("#search");
const toast = document.querySelector("#toast");
let filter = "All";
let toastTimer;
function render() {
  const query = search.value.trim().toLowerCase();
  const visible = candidates.filter(person => {
    const matchesQuery = `${person.name} ${person.role} ${person.company}`.toLowerCase().includes(query);
    const matchesFilter = filter === "All" || person.stage === filter;
    return matchesQuery && matchesFilter;
  });
  rows.innerHTML = visible.map((person, index) => `<tr tabindex="0" data-name="${person.name}">
    <td><div class="person"><span class="person-avatar ${person.tone}">${person.initials}</span><span><b class="person-name">${person.name}</b><small class="person-email">${person.email}</small></span></div></td>
    <td><span class="role">${person.role}</span><small class="company">${person.company}</small></td>
    <td><span class="stage ${person.stage.toLowerCase()}">${person.stage}</span></td>
    <td><span class="score ${person.score >= 85 ? "high" : person.score < 80 ? "mid" : ""}">${person.score}%</span></td>
    <td>${person.date}</td><td><button class="row-more" aria-label="More options for ${person.name}">···</button></td>
  </tr>`).join("") || `<tr><td colspan="6" class="empty-row">No candidates match this search.</td></tr>`;
  document.querySelector("#shown-count").textContent = visible.length;
}
function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2400);
}
search.addEventListener("input", render);
document.querySelectorAll(".filter-tab").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll(".filter-tab").forEach(tab => tab.classList.remove("selected"));
  button.classList.add("selected");
  filter = button.dataset.filter === "Review" ? "Review" : button.dataset.filter === "Interview" ? "Interview" : "All";
  render();
}));
document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll(".nav-item").forEach(item => item.classList.remove("active"));
  button.classList.add("active");
  document.querySelector("#current-view").textContent = button.dataset.view;
  if (button.dataset.view !== "Overview") showToast(`${button.dataset.view} workspace is in the next build step.`);
}));
rows.addEventListener("click", event => {
  const row = event.target.closest("tr[data-name]");
  if (!row) return;
  rows.querySelectorAll("tr").forEach(item => item.classList.remove("selected"));
  row.classList.add("selected");
  showToast(`${row.dataset.name} selected for review.`);
});
document.querySelector("#new-job").addEventListener("click", () => showToast("Job creation is in the next build step."));
document.querySelector("#all-candidates").addEventListener("click", () => {
  document.querySelector('[data-view="Candidates"]').click();
});
document.addEventListener("keydown", event => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    search.focus();
  }
});
render();
