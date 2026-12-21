const $ = selector => document.querySelector(selector);
const authScreen = $("#auth-screen");
const appFrame = $("#app-frame");
const authForm = $("#auth-form");
const jobDialog = $("#job-dialog");
const jobForm = $("#job-form");
const toast = $("#toast");
let recruiter = null;
let jobs = [];
let editingJobId = null;
let toastTimer;

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
}
async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    credentials: "same-origin",
    headers: {"Content-Type":"application/json", ...(options.headers || {})}
  });
  const data = response.status === 204 ? null : await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data?.detail || "The request could not be completed.");
  return data;
}
function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2500);
}
function initials(username) {
  return username.split(/[._@ -]+/).filter(Boolean).slice(0, 2).map(part => part[0].toUpperCase()).join("") || "R";
}
function showAuth(needsSetup) {
  appFrame.hidden = true;
  authScreen.hidden = false;
  $("#auth-title").textContent = needsSetup ? "Set up your workspace" : "Welcome back";
  $("#auth-copy").textContent = needsSetup
    ? "Create the recruiter account for this private workspace."
    : "Sign in to manage your hiring workspace.";
  $("#auth-submit").textContent = needsSetup ? "Create account" : "Sign in";
  $("#auth-password").autocomplete = needsSetup ? "new-password" : "current-password";
  $("#auth-footnote").textContent = needsSetup
    ? "Use a password with at least 12 characters. Your password is stored as a salted hash."
    : "Your password is stored as a salted hash on this device.";
  authForm.dataset.mode = needsSetup ? "setup" : "login";
}
function jobCountLabel(count) {
  return `${count} ${count === 1 ? "job" : "jobs"}`;
}
function renderJobs() {
  const query = $("#job-search").value.trim().toLowerCase();
  const visible = jobs.filter(job => `${job.title} ${job.company} ${job.location}`.toLowerCase().includes(query));
  $("#job-nav-count").textContent = jobs.filter(job => job.status === "open").length;
  $("#open-job-count").textContent = jobs.filter(job => job.status === "open").length;
  $("#jobs-heading").textContent = jobCountLabel(jobs.length);
  $("#jobs-empty").hidden = jobs.length !== 0;
  $("#jobs-list").hidden = jobs.length === 0 || visible.length === 0;
  if (jobs.length && !visible.length) {
    $("#jobs-list").innerHTML = '<div class="jobs-no-results">No jobs match your search.</div>';
  } else {
    $("#jobs-list").innerHTML = visible.map(job => {
      const experience = job.min_experience_years == null ? "No experience minimum" : `${job.min_experience_years}+ years`;
      const status = job.status[0].toUpperCase() + job.status.slice(1);
      return `<article class="job-row">
        <div class="job-symbol">▣</div><div class="job-main"><div class="job-title-line"><h3>${escapeHtml(job.title)}</h3><span class="job-status ${escapeHtml(job.status)}">${escapeHtml(status)}</span></div>
        <p>${escapeHtml(job.company || "Company not set")} <span>·</span> ${escapeHtml(job.location || "Location not set")}</p>
        <small>${escapeHtml(experience)} <span>·</span> Updated ${new Date(job.updated_at).toLocaleDateString()}</small></div>
        <div class="job-actions"><button type="button" class="job-action" data-action="edit" data-id="${job.id}">Edit</button>
        <button type="button" class="job-action" data-action="status" data-id="${job.id}">${job.status === "open" ? "Pause" : job.status === "paused" ? "Reopen" : "Restore"}</button>
        <button type="button" class="job-action archive-action" data-action="archive" data-id="${job.id}">${job.status === "archived" ? "Archived" : "Archive"}</button></div>
      </article>`;
    }).join("");
  }
  $("#overview-empty-title").textContent = jobs.length ? "Your jobs are ready" : "Your workspace is ready";
  $("#overview-empty-copy").textContent = jobs.length
    ? `${jobCountLabel(jobs.length)} saved. Candidate management is the next build step.`
    : "Add a role to start organizing your hiring work.";
}
async function loadJobs() {
  jobs = await api("/api/jobs");
  renderJobs();
}
function openJobDialog(job = null) {
  editingJobId = job?.id ?? null;
  jobForm.reset();
  $("#job-error").textContent = "";
  $("#job-dialog-title").textContent = job ? "Edit job" : "Create a job";
  $("#save-job").textContent = job ? "Save changes" : "Save job";
  if (job) {
    jobForm.elements.title.value = job.title;
    jobForm.elements.company.value = job.company;
    jobForm.elements.location.value = job.location;
    jobForm.elements.description.value = job.description;
    jobForm.elements.min_experience_years.value = job.min_experience_years ?? "";
  }
  jobDialog.showModal();
}
async function setJobStatus(job, status) {
  try {
    await api(`/api/jobs/${job.id}`, {method:"PATCH", body:JSON.stringify({status})});
    await loadJobs();
    showToast(`Job ${status === "open" ? "reopened" : status}.`);
  } catch (error) {
    showToast(error.message);
  }
}

async function start() {
  try {
    const session = await api("/api/auth/me");
    recruiter = session;
    authScreen.hidden = true;
    appFrame.hidden = false;
    const name = recruiter.username;
    $("#welcome-name").textContent = name;
    $("#profile-name").textContent = name;
    $("#profile-avatar").textContent = initials(name);
    $("#top-avatar").textContent = initials(name);
    await loadJobs();
  } catch {
    try {
      const state = await api("/api/auth/state");
      showAuth(state.needs_setup);
    } catch {
      showAuth(true);
      $("#auth-error").textContent = "HireLens could not connect to its local service. Refresh the page and try again.";
    }
  }
}

authForm.addEventListener("submit", async event => {
  event.preventDefault();
  $("#auth-error").textContent = "";
  const submit = $("#auth-submit");
  submit.disabled = true;
  try {
    const payload = {username:$("#auth-username").value.trim(), password:$("#auth-password").value};
    const path = authForm.dataset.mode === "setup" ? "/api/auth/setup" : "/api/auth/login";
    await api(path, {method:"POST", body:JSON.stringify(payload)});
    $("#auth-password").value = "";
    await start();
  } catch (error) {
    $("#auth-error").textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});
$("#logout-button").addEventListener("click", async () => {
  try { await api("/api/auth/logout", {method:"POST", body:"{}"}); }
  finally { recruiter = null; showAuth(false); $("#auth-username").value = ""; $("#auth-password").value = ""; }
});
$("#new-job").addEventListener("click", () => openJobDialog());
$("#new-job-from-list").addEventListener("click", () => openJobDialog());
$("#empty-new-job").addEventListener("click", () => openJobDialog());
$("#empty-job-create").addEventListener("click", () => openJobDialog());
$("#open-jobs").addEventListener("click", () => document.querySelector('[data-view="Jobs"]').click());
$("#cancel-job").addEventListener("click", () => jobDialog.close());
$("#close-job-dialog").addEventListener("click", () => jobDialog.close());
$("#job-search").addEventListener("input", renderJobs);
jobForm.addEventListener("submit", async event => {
  event.preventDefault();
  const save = $("#save-job");
  save.disabled = true;
  $("#job-error").textContent = "";
  const form = new FormData(jobForm);
  const years = form.get("min_experience_years");
  const payload = {
    title:String(form.get("title")).trim(),
    company:String(form.get("company")).trim(),
    location:String(form.get("location")).trim(),
    description:String(form.get("description")).trim(),
    min_experience_years:years === "" ? null : Number(years)
  };
  try {
    if (editingJobId) await api(`/api/jobs/${editingJobId}`, {method:"PATCH", body:JSON.stringify(payload)});
    else await api("/api/jobs", {method:"POST", body:JSON.stringify(payload)});
    jobDialog.close();
    await loadJobs();
    showToast(editingJobId ? "Job details updated." : "Job created.");
  } catch (error) {
    $("#job-error").textContent = error.message;
  } finally {
    save.disabled = false;
  }
});
$("#jobs-list").addEventListener("click", async event => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const job = jobs.find(item => item.id === Number(button.dataset.id));
  if (!job) return;
  if (button.dataset.action === "edit") openJobDialog(job);
  if (button.dataset.action === "status") await setJobStatus(job, job.status === "open" ? "paused" : "open");
  if (button.dataset.action === "archive" && job.status !== "archived") await setJobStatus(job, "archived");
});
document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll(".nav-item").forEach(item => item.classList.remove("active"));
  button.classList.add("active");
  const view = button.dataset.view;
  $("#current-view").textContent = view;
  $("#overview-view").hidden = view === "Jobs";
  $("#jobs-view").hidden = view !== "Jobs";
  if (view === "Candidates" || view === "Reports") showToast(`${view} tools are coming in the next build steps.`);
}));
start();
