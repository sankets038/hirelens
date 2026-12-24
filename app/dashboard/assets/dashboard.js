const $ = selector => document.querySelector(selector);
const authScreen = $("#auth-screen");
const appFrame = $("#app-frame");
const authForm = $("#auth-form");
const jobDialog = $("#job-dialog");
const jobForm = $("#job-form");
const candidateDialog = $("#candidate-dialog");
const candidateForm = $("#candidate-form");
const resumeDialog = $("#resume-dialog");
const toast = $("#toast");
let recruiter = null;
let jobs = [];
let applications = [];
let resumeEvidence = [];
let editingJobId = null;
let selectedCandidateJobId = null;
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
      const label = job.status[0].toUpperCase() + job.status.slice(1);
      return `<article class="job-row">
        <div class="job-symbol">▣</div><div class="job-main"><div class="job-title-line"><h3>${escapeHtml(job.title)}</h3><span class="job-status ${escapeHtml(job.status)}">${escapeHtml(label)}</span></div>
        <p>${escapeHtml(job.company || "Company not set")} <span>·</span> ${escapeHtml(job.location || "Location not set")}</p>
        <small>${escapeHtml(experience)} <span>·</span> Updated ${new Date(job.updated_at).toLocaleDateString()}</small></div>
        <div class="job-actions"><button type="button" class="job-action" data-action="candidates" data-id="${job.id}">Candidates</button>
        <button type="button" class="job-action" data-action="edit" data-id="${job.id}">Edit</button>
        <button type="button" class="job-action" data-action="status" data-id="${job.id}">${job.status === "open" ? "Pause" : "Reopen"}</button>
        <button type="button" class="job-action archive-action" data-action="archive" data-id="${job.id}">${job.status === "archived" ? "Archived" : "Archive"}</button></div>
      </article>`;
    }).join("");
  }
  $("#overview-empty-title").textContent = jobs.length ? "Your jobs are ready" : "Your workspace is ready";
  $("#overview-empty-copy").textContent = jobs.length
    ? `${jobCountLabel(jobs.length)} saved. Add candidates to start a pipeline.`
    : "Add a role to start organizing your hiring work.";
}
async function loadCandidateJobs() {
  const selector = $("#candidate-job-select");
  const previous = selectedCandidateJobId || Number(selector.value) || null;
  selector.innerHTML = jobs.map(job => `<option value="${job.id}">${escapeHtml(job.title)} · ${escapeHtml(job.status)}</option>`).join("");
  if (!jobs.length) {
    selectedCandidateJobId = null;
    selector.disabled = true;
    $("#add-candidate").disabled = true;
    applications = [];
    renderApplications();
    return;
  }
  selector.disabled = false;
  selectedCandidateJobId = jobs.some(job => job.id === previous) ? previous : (jobs.find(job => job.status === "open") || jobs[0]).id;
  selector.value = selectedCandidateJobId;
  const selectedJob = jobs.find(job => job.id === selectedCandidateJobId);
  $("#add-candidate").disabled = selectedJob.status !== "open";
  $("#add-candidate").title = selectedJob.status === "open" ? "Add a candidate to this job" : "Reopen this job before adding candidates";
  await loadApplications();
}
async function loadApplications() {
  if (!selectedCandidateJobId) return;
  applications = await api(`/api/jobs/${selectedCandidateJobId}/applications`);
  renderApplications();
}
function renderApplications() {
  const query = $("#candidate-search").value.trim().toLowerCase();
  const visible = applications.filter(app => `${app.candidate.full_name} ${app.candidate.email || ""}`.toLowerCase().includes(query));
  const selectedJob = jobs.find(job => job.id === selectedCandidateJobId);
  $("#candidate-empty").querySelector("h3").textContent = selectedJob ? "No candidates yet" : "Choose a job to begin";
  $("#candidate-empty").querySelector("p").textContent = selectedJob ? "Add a profile or upload a PDF resume to this role." : "Open a job first, then add candidates to its pipeline.";
  $("#candidate-empty-job").textContent = selectedJob ? "+ Add the first candidate" : "View jobs";
  $("#candidate-list-heading").textContent = `${applications.length} ${applications.length === 1 ? "candidate" : "candidates"}`;
  $("#candidate-list-subtitle").textContent = applications.length ? "Candidates attached to the selected role." : "Candidate profiles are private to your workspace.";
  $("#candidate-empty").hidden = applications.length > 0;
  $("#candidate-list").hidden = applications.length === 0 || visible.length === 0;
  if (applications.length && !visible.length) {
    $("#candidate-list").innerHTML = '<div class="jobs-no-results">No candidates match your search.</div>';
    $("#candidate-list").hidden = false;
    return;
  }
  $("#candidate-list").innerHTML = visible.map(app => {
    const person = app.candidate;
    const nameInitials = initials(person.full_name);
    const experience = person.experience_years == null ? "Experience not listed" : `${person.experience_years} years experience`;
    const resumeTag = person.has_resume ? `<span class="candidate-tag resume-ready">PDF resume saved</span>` : `<span class="candidate-tag">No resume</span>`;
    return `<article class="candidate-entry"><span class="person-avatar">${escapeHtml(nameInitials)}</span><div class="candidate-info"><strong>${escapeHtml(person.full_name)}</strong><small>${escapeHtml(person.email || "Email not provided")} · ${escapeHtml(experience)}</small></div>
      ${resumeTag}<span class="candidate-tag">Added ${new Date(app.created_at).toLocaleDateString()}</span>
      ${person.has_resume ? `<button type="button" class="job-action" data-resume="${app.id}">Review resume</button>` : ""}</article>`;
  }).join("");
}
async function loadJobs() {
  jobs = await api("/api/jobs");
  renderJobs();
  const candidates = await api("/api/candidates");
  $("#candidate-count").textContent = candidates.length;
  $("#candidate-nav-count").textContent = candidates.length;
  await loadCandidateJobs();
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
async function setJobStatus(job, nextStatus) {
  try {
    await api(`/api/jobs/${job.id}`, {method:"PATCH", body:JSON.stringify({status:nextStatus})});
    await loadJobs();
    showToast(`Job ${nextStatus === "open" ? "reopened" : nextStatus}.`);
  } catch (error) {
    showToast(error.message);
  }
}
async function start() {
  try {
    recruiter = await api("/api/auth/me");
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
  const payload = {title:String(form.get("title")).trim(), company:String(form.get("company")).trim(),
    location:String(form.get("location")).trim(), description:String(form.get("description")).trim(),
    min_experience_years:years === "" ? null : Number(years)};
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
  if (button.dataset.action === "candidates") {
    selectedCandidateJobId = job.id;
    document.querySelector('[data-view="Candidates"]').click();
    await loadCandidateJobs();
  }
});
$("#candidate-job-select").addEventListener("change", async event => {
  selectedCandidateJobId = Number(event.target.value) || null;
  const job = jobs.find(item => item.id === selectedCandidateJobId);
  $("#add-candidate").disabled = !job || job.status !== "open";
  await loadApplications();
});
$("#candidate-search").addEventListener("input", renderApplications);
$("#add-candidate").addEventListener("click", () => {
  if (!selectedCandidateJobId) return showToast("Create an open job before adding candidates.");
  candidateForm.reset();
  $("#candidate-error").textContent = "";
  candidateDialog.showModal();
});
$("#candidate-empty-job").addEventListener("click", () => {
  if (!jobs.length) document.querySelector('[data-view="Jobs"]').click();
  else if (selectedCandidateJobId) $("#add-candidate").click();
});
$("#cancel-candidate").addEventListener("click", () => candidateDialog.close());
$("#close-candidate-dialog").addEventListener("click", () => candidateDialog.close());
candidateForm.addEventListener("submit", async event => {
  event.preventDefault();
  const submit = $("#save-candidate");
  const errorBox = $("#candidate-error");
  submit.disabled = true;
  errorBox.textContent = "";
  const form = new FormData(candidateForm);
  const name = String(form.get("full_name")).trim();
  const email = String(form.get("email")).trim();
  const file = form.get("resume");
  try {
    if (!selectedCandidateJobId) throw new Error("Choose a job before adding a candidate.");
    const job = jobs.find(item => item.id === selectedCandidateJobId);
    if (!job || job.status !== "open") throw new Error("Reopen this job before adding candidates.");
    if (file && file.size > 0) {
      const upload = new FormData();
      upload.set("full_name", name);
      if (email) upload.set("email", email);
      upload.set("resume", file);
      const response = await fetch(`/api/jobs/${selectedCandidateJobId}/applications/upload`, {method:"POST", credentials:"same-origin", body:upload});
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail || "Resume upload failed.");
    } else {
      const candidate = await api("/api/candidates", {method:"POST", body:JSON.stringify({full_name:name, email:email || null})});
      await api(`/api/jobs/${selectedCandidateJobId}/applications`, {method:"POST", body:JSON.stringify({candidate_id:candidate.id})});
    }
    candidateDialog.close();
    await loadJobs();
    $("#candidate-job-select").value = selectedCandidateJobId;
    await loadApplications();
    showToast(file && file.size ? "Resume uploaded and candidate added." : "Candidate added to the job.");
  } catch (error) {
    errorBox.textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});
$("#candidate-list").addEventListener("click", async event => {
  const button = event.target.closest("[data-resume]");
  if (!button) return;
  try {
    const result = await api(`/api/applications/${button.dataset.resume}/resume`);
    $("#resume-title").textContent = result.filename || "Resume evidence";
    $("#resume-text").textContent = result.text || "No text could be extracted from this resume.";
    renderResumeEvidence(result.evidence || []);
    const original = $("#open-original-resume");
    original.hidden = !result.has_pdf;
    original.href = `/api/applications/${button.dataset.resume}/resume/pdf`;
    resumeDialog.dataset.applicationId = button.dataset.resume;
    resumeDialog.showModal();
  } catch (error) {
    showToast(error.message);
  }
});
function renderResumeEvidence(evidence) {
  resumeEvidence = evidence;
  const list = $("#resume-evidence-list");
  if (!evidence.length) {
    list.innerHTML = '<div class="evidence-empty">No matching evidence was extracted. You can still review the full resume text below.</div>';
    return;
  }
  list.innerHTML = evidence.map(item => {
    const status = item.review_status || "unreviewed";
    const statusLabel = status === "verified" ? "Verified" : status === "needs_followup" ? "Needs follow-up" : "Needs review";
    return `<article class="evidence-item"><div class="evidence-item-top"><span class="evidence-category">${escapeHtml(item.category)}</span><span class="evidence-status ${escapeHtml(status)}">${statusLabel}</span></div>
      <h3>${escapeHtml(item.claim)}</h3><blockquote>${escapeHtml(item.excerpt)}</blockquote><small>Resume page ${item.source_page}</small>
      <div class="evidence-actions"><button type="button" class="job-action" data-evidence-id="${item.id}" data-evidence-status="verified">Mark verified</button><button type="button" class="job-action" data-evidence-id="${item.id}" data-evidence-status="needs_followup">Needs follow-up</button></div></article>`;
  }).join("");
}
$("#resume-evidence-list").addEventListener("click", async event => {
  const button = event.target.closest("[data-evidence-id]");
  if (!button) return;
  button.disabled = true;
  try {
    const result = await api(`/api/applications/${resumeDialog.dataset.applicationId}/evidence/${button.dataset.evidenceId}`, {
      method:"PATCH", body:JSON.stringify({review_status:button.dataset.evidenceStatus})
    });
    renderResumeEvidence(resumeEvidence.map(item => item.id === result.id
      ? {...item, review_status:result.review_status, reviewed_at:result.reviewed_at}
      : item));
  } catch (error) {
    showToast(error.message);
    button.disabled = false;
  }
});
$("#close-resume-dialog").addEventListener("click", () => resumeDialog.close());
document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", async () => {
  document.querySelectorAll(".nav-item").forEach(item => item.classList.remove("active"));
  button.classList.add("active");
  const view = button.dataset.view;
  $("#current-view").textContent = view;
  $("#overview-view").hidden = view === "Jobs" || view === "Candidates";
  $("#jobs-view").hidden = view !== "Jobs";
  $("#candidates-view").hidden = view !== "Candidates";
  if (view === "Candidates") await loadCandidateJobs();
  if (view === "Reports") showToast("Reports are coming with screening results.");
}));
start();
