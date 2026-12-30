const $ = id => document.getElementById(id);
const api = (p, opts) => fetch(p, opts)
  .then(r => r.json().then(d => ({ ok: r.ok, status: r.status, d })).catch(() => ({ ok: r.ok, status: r.status, d: {} })))
  .catch(() => ({ ok: false, status: 0, d: { error: 'Server unreachable — check your connection and try again' } }));
let currentUser = null;
let jobById = {}; // id -> job, so card buttons never need a title baked into inline JS

/* ---------------- theme: Light / Dark / System ---------------- */
function applyTheme(choice) {
  let theme = choice;
  if (choice === 'system') {
    theme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  document.documentElement.setAttribute('data-theme', theme);
  document.documentElement.setAttribute('data-theme-choice', choice);
  try { localStorage.setItem('jobpilot-theme', choice); } catch (e) {}
  document.querySelectorAll('#themeControl .theme-btn').forEach(b => {
    b.setAttribute('aria-pressed', String(b.dataset.themeValue === choice));
    b.classList.toggle('active', b.dataset.themeValue === choice);
  });
}
function initTheme() {
  let saved = 'light';
  try { saved = localStorage.getItem('jobpilot-theme') || 'light'; } catch (e) {}
  applyTheme(saved);
  document.querySelectorAll('#themeControl .theme-btn').forEach(b => {
    b.addEventListener('click', () => applyTheme(b.dataset.themeValue));
  });
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
    let choice = 'light';
    try { choice = localStorage.getItem('jobpilot-theme') || 'light'; } catch (e) {}
    if (choice === 'system') applyTheme('system');
  });
}
initTheme();

async function loadHealth() {
  const { ok, d } = await api('/api/health');
  $('health').textContent = ok ? '● Server OK' : 'Server unreachable';
}

/* ---------------- auth ---------------- */
function showLoggedOut() {
  currentUser = null;
  $('landing').hidden = false;
  $('authCard').hidden = false;
  $('checkJobSection').hidden = false;
  $('guestJobsSection').hidden = false;
  loadGuestJobs();
  $('appMain').hidden = true;
  $('appNav').hidden = true;
  $('userBox').hidden = true;
  $('navAdminBtn').hidden = true;
}
function showLoggedIn(user) {
  currentUser = user;
  $('landing').hidden = true;
  $('authCard').hidden = true;
  $('checkJobSection').hidden = true;
  $('guestJobsSection').hidden = true;
  $('appMain').hidden = false;
  $('appNav').hidden = false;
  $('userBox').hidden = false;
  $('userName').textContent = user.name;
  $('settingsName').value = user.name;
  $('navAdminBtn').hidden = !user.is_admin;
  showPage(pageFromHash());
}
async function checkAuth() {
  const { ok, d } = await api('/api/auth/me');
  if (ok && d.user) {
    showLoggedIn(d.user);
    loadProfile(); loadJobs(); loadAnalytics(); loadSkillGap();
  } else {
    showLoggedOut();
  }
}
function setAuthMode(mode) {
  const login = mode === 'login';
  $('authTitle').textContent = login ? 'Login' : 'Create account';
  $('loginForm').hidden = !login;
  $('registerForm').hidden = login;
  $('showLoginBtn').classList.toggle('active', login);
  $('showRegisterBtn').classList.toggle('active', !login);
  $('authMsg').textContent = '';
}
/* ---------------- sub-pages: hash routing ---------------- */
const PAGES = ['dashboard', 'jobs', 'check-job', 'analytics', 'skill-gap', 'profile', 'admin'];
function pageFromHash() {
  const h = (location.hash || '').replace(/^#\/?/, '');
  return PAGES.includes(h) ? h : 'dashboard';
}
function showPage(page) {
  if (!PAGES.includes(page)) page = 'dashboard';
  if (page === 'admin' && !(currentUser && currentUser.is_admin)) page = 'dashboard';
  document.querySelectorAll('.page').forEach(el => { el.hidden = el.id !== 'page-' + page; });
  document.querySelectorAll('#appNav .nav-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.page === page);
  });
  if (('#/' + page) !== location.hash) history.replaceState(null, '', '#/' + page);
  if (!currentUser) return;
  if (page === 'dashboard') loadDashboard();
  else if (page === 'jobs') loadJobs();
  else if (page === 'analytics') loadAnalytics();
  else if (page === 'skill-gap') loadSkillGap();
  else if (page === 'profile') { loadProfile(); loadProfilePage(); }
  else if (page === 'admin') loadAdmin();
}
document.querySelectorAll('#appNav .nav-btn').forEach(b => {
  b.addEventListener('click', () => showPage(b.dataset.page));
});
window.addEventListener('hashchange', () => { if (currentUser) showPage(pageFromHash()); });

$('showLoginBtn').onclick = () => setAuthMode('login');
$('showRegisterBtn').onclick = () => setAuthMode('register');
$('getStartedBtn').onclick = () => {
  $('authCard').hidden = false;
  $('authCard').scrollIntoView({ behavior: 'smooth' });
  $('loginEmail').focus();
};
$('loginForm').addEventListener('submit', async e => {
  e.preventDefault();
  const body = { email: $('loginEmail').value, password: $('loginPassword').value };
  const { ok, d } = await api('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!ok) { $('loginMsg').textContent = d.error || 'Login failed'; return; }
  $('loginMsg').textContent = '';
  e.target.reset();
  checkAuth();
});
$('registerForm').addEventListener('submit', async e => {
  e.preventDefault();
  const body = { name: $('regName').value, email: $('regEmail').value, password: $('regPassword').value };
  const { ok, d } = await api('/api/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!ok) { $('registerMsg').textContent = d.error || 'Registration failed'; return; }
  $('registerMsg').textContent = '';
  e.target.reset();
  checkAuth();
});
$('logoutBtn').onclick = async () => {
  await api('/api/auth/logout', { method: 'POST' });
  showLoggedOut();
};
$('settingsForm').addEventListener('submit', async e => {
  e.preventDefault();
  const { ok, d } = await api('/api/auth/account', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: $('settingsName').value }) });
  $('settingsMsg').textContent = ok ? 'Display name saved' : (d.error || 'Save failed');
  if (ok) { $('userName').textContent = d.user.name; loadProfile(); }
});
$('passwordForm').addEventListener('submit', async e => {
  e.preventDefault();
  const { ok, d } = await api('/api/auth/change-password', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ current_password: $('currentPassword').value, new_password: $('newPassword').value }) });
  $('passwordMsg').textContent = ok ? 'Password changed' : (d.error || 'Change failed');
  if (ok) e.target.reset();
});

/* ---------------- profile / jobs (unchanged behaviour, auth-guarded) ---------------- */
async function loadProfile() {
  const { ok, d } = await api('/api/profile');
  if (!ok) { if (d && d.error === 'login required') showLoggedOut(); return; }
  $('pName').value = d.name || ''; $('pSkills').value = d.skills || '';
  $('pExp').value = d.experience_level || ''; $('pLoc').value = d.preferred_location || '';
  $('pSalary').value = d.min_salary || ''; $('pProject').value = d.project || '';
}
$('profileForm').addEventListener('submit', async e => {
  e.preventDefault();
  const body = { name: $('pName').value, skills: $('pSkills').value, experience_level: $('pExp').value,
    preferred_location: $('pLoc').value, min_salary: $('pSalary').value, project: $('pProject').value };
  const { ok } = await api('/api/profile', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  $('profileMsg').textContent = ok ? 'Saved ✓' : 'Save failed';
  if (ok) { loadJobs(); loadAnalytics(); loadSkillGap(); }
});

async function loadJobs() {
  const q = new URLSearchParams({ search: $('search').value, min_match: $('minMatch').value, min_salary: $('minSalary').value || '0' });
  const { ok, d } = await api('/api/jobs?' + q);
  if (!ok) { if (d && d.error === 'login required') showLoggedOut(); else $('jobs').innerHTML = '<p>Could not load jobs — ' + esc(d.error || 'server error') + '</p>'; return; }
  const status = $('statusFilter').value;
  let jobs = (d.jobs || []).filter(j => !status || j.status === status);
  const sort = ($('sortBy') || {}).value || 'smart';
  const salaryNum = j => {
    if (!j.salary) return 0;
    const nums = (String(j.salary).match(/[\d,]+(?:\.\d+)?/g) || []).map(n => parseFloat(n.replace(/,/g, '')));
    if (!nums.length) return 0;
    let amt = Math.max(...nums);
    const s = String(j.salary).toLowerCase();
    if (s.includes('year') || s.includes('annum') || s.includes('annual')) amt /= 12;
    if (s.includes('$') || s.includes('usd')) amt *= 83;
    return amt;
  };
  if (sort === 'newest') jobs.sort((a, b) => String(b.posted_date || '').localeCompare(String(a.posted_date || '')));
  else if (sort === 'trust') jobs.sort((a, b) => (b.trust_score ?? 0) - (a.trust_score ?? 0));
  else if (sort === 'salary') jobs.sort((a, b) => salaryNum(b) - salaryNum(a));
  else if (sort === 'match') jobs.sort((a, b) => b.match_pct - a.match_pct);
  else jobs.sort((a, b) => b.smart_score - a.smart_score);
  jobById = {};
  jobs.forEach(j => { jobById[j.id] = j; });
  $('jobCount').textContent = `(${jobs.length})`;
  $('jobsEmpty').hidden = jobs.length > 0;
  $('jobs').innerHTML = jobs.length ? jobs.map(j => `
    <article class="job">
      <h3>${esc(j.title)}</h3>
      <p class="meta">${esc(j.company)} · ${esc(j.location || 'Remote')} · ${esc(j.salary || 'Salary not listed')}</p>
      <p class="meta">Source: ${esc(j.source)} · Posted: ${esc(j.posted_date || '—')} · Status: <b>${esc(j.status)}</b></p>
      <span class="badge smart ${j.smart_score >= 60 ? 'high' : j.smart_score >= 40 ? 'mid' : 'low'}">Smart ${j.smart_score}</span>
      ${trustBadge(j)}
      <span class="badge ${j.match_pct >= 50 ? 'high' : j.match_pct >= 25 ? 'mid' : 'low'}">${j.match_pct}% match</span>
      ${trustFlagsHtml(j)}
      <div>Matched: ${j.matched_skills.map(s => `<span class="chip">${esc(s)}</span>`).join('') || '<i>none</i>'}</div>
      <div>Missing: ${j.missing_skills.map(s => `<span class="chip miss">${esc(s)}</span>`).join('')}</div>
      <div class="actions">
        <a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener noreferrer"><button type="button">View job</button></a>
        <select id="cl-${j.id}">
          <option value="detailed">Detailed letter</option>
          <option value="short">Short letter</option>
          <option value="email">Email letter</option>
        </select>
        <button onclick="coverLetter(${j.id})">Cover letter</button>
        <button onclick="resumeTips(${j.id})">Resume tips</button>
        <button onclick="interviewPrep(${j.id})">Interview prep</button>
        <select onchange="setStatus(${j.id}, this.value)">
          ${['Saved','Applied','Interview','Offer','Rejected'].map(s => `<option ${s === j.status ? 'selected' : ''}>${s}</option>`).join('')}
        </select>
      </div>
      <textarea placeholder="Notes…" onchange="saveNotes(${j.id}, this.value)">${esc(j.notes || '')}</textarea>
    </article>`).join('') : '<p>No jobs match these filters.</p>';
}
function safeUrl(u) { return /^https?:\/\//i.test(String(u || '')) ? String(u) : '#'; }
function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

/* ---------------- Trust Score (Scam Shield) ---------------- */
function trustBand(score) { return score >= 75 ? 'high' : score >= 50 ? 'mid' : 'low'; }
function trustBadge(j) {
  if (j.trust_score === undefined || j.trust_score === null) return '';
  return `<span class="badge trust ${trustBand(j.trust_score)}" title="${esc(j.trust_verdict || '')}">Trust ${j.trust_score}</span>`;
}
function trustFlagsHtml(j) {
  const red = j.trust_red_flags || [];
  if (!red.length) return '<div class="trust-ok">Scam check: no red flags found</div>';
  const shown = red.slice(0, 4);
  const more = red.length - shown.length;
  return `<div class="trust-flags"><b>Scam check — ${esc(j.trust_verdict || '')}:</b><ul>`
    + shown.map(f => `<li>${esc(f.flag)}</li>`).join('')
    + (more > 0 ? `<li>+${more} more warning${more > 1 ? 's' : ''}</li>` : '')
    + '</ul></div>';
}

function jobTitle(id) { return (jobById[id] && jobById[id].title) || 'this job'; }
async function coverLetter(id) {
  const variant = ($('cl-' + id) || {}).value || 'detailed';
  const { ok, d } = await api(`/api/jobs/${id}/cover-letter`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ variant }) });
  showModal(ok ? `Cover Letter (${variant}) — ${jobTitle(id)}` : 'Error', ok ? d.cover_letter : (d.error || 'Failed'));
}
async function resumeTips(id) {
  const { ok, d } = await api(`/api/jobs/${id}/resume-tips`, { method: 'POST' });
  if (!ok) { showModal('Error', d.error || 'Failed'); return; }
  const text = d.tips.map((t, i) => `${i + 1}. ${t}`).join('\n\n')
    + `\n\nDO NOT CLAIM for this role:\n${d.do_not_claim_note}`;
  showModal(`Resume Tips — ${jobTitle(id)}`, text);
}
async function interviewPrep(id) {
  const { ok, d } = await api(`/api/jobs/${id}/interview-prep`, { method: 'POST' });
  if (!ok) { showModal('Error', d.error || 'Failed'); return; }
  const text = d.questions.map((q, i) => `Q${i + 1} [${q.skill}]: ${q.question}\nTip: ${q.tip}`).join('\n\n');
  showModal(`Interview Prep — ${jobTitle(id)}`, text);
}
async function setStatus(id, status) {
  await api(`/api/jobs/${id}/status`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status }) });
  loadJobs(); loadAnalytics();
}
async function saveNotes(id, notes) {
  await api(`/api/jobs/${id}/status`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ notes }) });
}
function closeModal() {
  const m = $('modal');
  if (m.classList.contains('hidden')) return;
  // Entrance animations use fill-mode, which would override the fade-out —
  // turn them off first so the closing transition can run.
  m.style.animation = 'none';
  m.querySelector('.modal-box').style.animation = 'none';
  m.classList.add('closing');
  setTimeout(() => {
    m.classList.add('hidden'); m.classList.remove('closing');
    m.style.animation = ''; m.querySelector('.modal-box').style.animation = '';
  }, 180);
}
function showModal(title, text) {
  $('modalTitle').textContent = title;
  $('modalBody').textContent = text;
  const m = $('modal');
  m.classList.remove('closing', 'hidden');
  void m.offsetWidth; // restart the fade/scale-in animation on reopen
  $('copyBtn').textContent = 'Copy';
}
$('modalClose').onclick = closeModal;
$('modal').addEventListener('click', e => { if (e.target === $('modal')) closeModal(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });
$('copyBtn').onclick = () => {
  const done = () => { $('copyBtn').textContent = 'Copied ✓'; };
  const text = $('modalBody').textContent;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
  } else fallbackCopy(text, done);
};
function fallbackCopy(text, done) {
  const ta = document.createElement('textarea');
  ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
  document.body.appendChild(ta); ta.select();
  try { document.execCommand('copy'); done(); } catch (e) { $('copyBtn').textContent = 'Copy failed — select the text manually'; }
  document.body.removeChild(ta);
}

$('fetchBtn').onclick = async () => {
  const btn = $('fetchBtn');
  btn.classList.add('loading'); btn.disabled = true;
  $('fetchMsg').textContent = 'Fetching live jobs…';
  try {
    const { ok, d } = await api('/api/jobs/fetch', { method: 'POST' });
    const errs = Object.values(d.errors || {});
    $('fetchMsg').textContent = ok ? `Done: ${d.added} new jobs added, ${d.total_jobs} total${errs.length ? ' — ' + errs.join(' ') : ''}` : (d.error || 'Fetch failed');
    loadJobs(); loadAnalytics(); loadSkillGap();
  } finally { btn.classList.remove('loading'); btn.disabled = false; }
};
$('scrapeBtn').onclick = async () => {
  const url = $('scrapeUrl').value.trim();
  if (!url) { $('scrapeMsg').textContent = 'Paste a job URL first.'; return; }
  const btn = $('scrapeBtn');
  btn.classList.add('loading'); btn.disabled = true;
  $('scrapeMsg').textContent = 'Scraping…';
  try {
    const { ok, d } = await api('/api/jobs/scrape', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url }) });
    $('scrapeMsg').textContent = ok ? `Saved: ${d.title} — ${d.company}` : (d.error || 'Scrape failed');
    if (ok) { $('scrapeUrl').value = ''; loadJobs(); loadAnalytics(); loadSkillGap(); }
  } finally { btn.classList.remove('loading'); btn.disabled = false; }
};
function renderDigestInto(el, d) {
  if (!el) return;
  const line = j => `• ${j.title} — ${j.company} (Smart ${j.smart_score}, Trust ${j.trust_score ?? '—'}, ${j.match_pct}% match)`;
  el.innerHTML = `<h3>Digest for ${esc(d.date)}</h3>
    <p><b>${d.new_count}</b> new in last 24h · <b>${d.applied_count}</b> applied · <b>${d.old_count}</b> older than 60 days · ${d.total_jobs} total jobs</p>
    <h4>Top 5 by Smart Score</h4><pre>${esc(d.top_5_by_smart_score.map(line).join('\n') || 'No jobs yet.')}</pre>
    ${d.old_jobs_over_60_days.length ? `<h4>Older than 60 days — verify before applying</h4><pre>${esc(d.old_jobs_over_60_days.map(line).join('\n'))}</pre>` : ''}`;
}
async function loadDashboard() {
  const { ok: okA, d: a } = await api('/api/analytics');
  if (okA) {
    $('dashboardStats').innerHTML = `
      <div class="stat"><b>${a.total_jobs}</b><span>Total jobs</span></div>
      <div class="stat"><b>${a.avg_smart_score ?? '—'}</b><span>Avg Smart Score</span></div>
      <div class="stat"><b>${a.applied_count}</b><span>Applied / in pipeline</span></div>
      <div class="stat"><b>${a.by_status?.Offer || 0}</b><span>Offers</span></div>
      <div class="stat"><b>${a.by_status?.Interview || 0}</b><span>Interviews</span></div>`;
  }
  const { ok, d } = await api('/api/digest');
  if (!ok) { $('dashboardDigest').textContent = 'Digest unavailable.'; return; }
  renderDigestInto($('dashboardDigest'), d);
  $('topJobs').innerHTML = d.top_5_by_smart_score.length
    ? d.top_5_by_smart_score.map(j => {
        const band = j.smart_score >= 60 ? 'high' : j.smart_score >= 40 ? 'mid' : 'low';
        const matchBand = j.match_pct >= 50 ? 'high' : j.match_pct >= 25 ? 'mid' : 'low';
        return `<div class="top-job"><b>${esc(j.title)}</b> — ${esc(j.company)} <span class="badge smart ${band}">Smart ${j.smart_score}</span> ${trustBadge(j)} <span class="badge ${matchBand}">${j.match_pct}% match</span></div>`;
      }).join('')
    : '<p>No jobs yet.</p>';
  $('topJobsEmpty').hidden = d.top_5_by_smart_score.length > 0;
}
async function loadProfilePage() {
  const { ok, d } = await api('/api/profile/summary');
  if (!ok) { $('profileSummary').textContent = 'Profile unavailable.'; return; }
  const u = d.user, pr = d.profile, s = d.stats;
  $('profileSummary').innerHTML = `
    <div class="profile-grid">
      <div><span class="kv-label">Name</span><b>${esc(u.name)}</b></div>
      <div><span class="kv-label">Email</span><b>${esc(u.email)}</b></div>
      <div><span class="kv-label">Member since</span><b>${esc((u.created_at || '').slice(0, 10) || '—')}</b></div>
      <div><span class="kv-label">Role</span><b>${u.is_admin ? 'Admin' : 'Member'}</b></div>
      <div><span class="kv-label">Experience</span><b>${esc(pr.experience_level || '—')}</b></div>
      <div><span class="kv-label">Preferred location</span><b>${esc(pr.preferred_location || '—')}</b></div>
      <div><span class="kv-label">Min salary</span><b>${esc(pr.min_salary ? '₹' + pr.min_salary + '/month' : '—')}</b></div>
      <div><span class="kv-label">Key project</span><b>${esc(pr.project || '—')}</b></div>
    </div>
    <div class="profile-skills"><span class="kv-label">Skills</span> ${(pr.skills || '').split(',').filter(x => x.trim()).map(x => `<span class="chip">${esc(x.trim())}</span>`).join('') || '<i>No skills listed yet — add them in Edit Profile below.</i>'}</div>
    <div class="stats" style="margin-top:16px">
      <div class="stat"><b>${s.total_jobs}</b><span>Total jobs</span></div>
      <div class="stat"><b>${s.applied}</b><span>Applied</span></div>
      <div class="stat"><b>${s.interviews}</b><span>Interviews</span></div>
      <div class="stat"><b>${s.offers}</b><span>Offers</span></div>
      <div class="stat"><b>${s.avg_smart_score}</b><span>Avg Smart Score</span></div>
    </div>`;
}
async function loadAdmin() {
  if (!(currentUser && currentUser.is_admin)) return;
  const { ok, d } = await api('/api/admin/stats');
  if (!ok) { $('adminStats').textContent = 'Admin stats unavailable.'; return; }
  $('adminStats').innerHTML = `
    <div class="stat"><b>${d.total_users}</b><span>Total users</span></div>
    <div class="stat"><b>${d.total_jobs}</b><span>Jobs in catalogue</span></div>
    <div class="stat"><b>${d.total_applications}</b><span>Applications</span></div>`;
  const { ok: okU, d: u } = await api('/api/admin/users');
  if (!okU) { $('adminUsersBody').innerHTML = '<tr><td colspan="5">Could not load users.</td></tr>'; return; }
  $('adminUsersEmpty').hidden = (u.users || []).length > 0;
  $('adminUsersBody').innerHTML = (u.users || []).map(x => `<tr>
    <td>${esc(x.name)}</td><td>${esc(x.email)}</td><td>${esc((x.created_at || '').slice(0, 10))}</td>
    <td>${x.is_admin ? '<span class="badge smart high">Admin</span>' : 'Member'}</td>
    <td class="admin-actions">
      ${x.is_admin
        ? `<button type="button" data-admin-action="remove-admin" data-user-id="${x.id}">Remove admin</button>`
        : `<button type="button" data-admin-action="make-admin" data-user-id="${x.id}">Make admin</button>`}
      <button type="button" data-admin-action="delete" data-user-id="${x.id}">Delete</button>
    </td></tr>`).join('');
}
$('adminUsersBody').addEventListener('click', async e => {
  const btn = e.target.closest('[data-admin-action]');
  if (!btn) return;
  const action = btn.dataset.adminAction, id = btn.dataset.userId;
  if (action === 'delete' && !confirm('Delete this user? Their profile and pipeline will be removed. This cannot be undone.')) return;
  const { ok, d } = await api(`/api/admin/users/${id}/${action}`, { method: 'POST' });
  $('adminMsg').textContent = ok ? 'Done.' : (d.error || 'Failed');
  if (ok) loadAdmin();
});
$('deleteAccountBtn').addEventListener('click', async () => {
  if (!confirm('Delete your JobPilot account? Your profile, pipeline and scraped jobs will be removed. This cannot be undone.')) return;
  if (!confirm('Are you really sure? Type OK to confirm — this is permanent.')) return;
  const res = await fetch('/api/auth/delete-account', { method: 'DELETE' });
  const d = await res.json().catch(() => ({}));
  if (res.ok) { showLoggedOut(); alert('Your account was deleted.'); }
  else $('deleteAccountMsg').textContent = d.error || 'Delete failed';
});

$('exportBtn').onclick = () => { window.open('/api/jobs/export?format=csv', '_blank'); };
$('digestBtn').onclick = async () => {
  const { ok, d } = await api('/api/digest');
  if (!ok) { $('digest').textContent = 'Digest failed.'; return; }
  renderDigestInto($('digest'), d);
};
let _searchTimer;
$('search').addEventListener('input', () => { clearTimeout(_searchTimer); _searchTimer = setTimeout(loadJobs, 300); });
$('minMatch').addEventListener('input', () => { $('minMatchVal').textContent = $('minMatch').value + '%'; loadJobs(); });
$('minSalary').addEventListener('input', loadJobs);
$('statusFilter').addEventListener('change', loadJobs);
$('sortBy').addEventListener('change', loadJobs);
$('jobsEmptyFetch').onclick = () => { showPage('jobs'); $('fetchBtn').click(); };

function barChart(title, items, labelKey, valKey) {
  // Each chart is wrapped in .chart-card so #charts can lay charts out
  // in a responsive grid (2 columns on desktop, 1 on mobile).
  if (!items.length) return `<div class="chart-card"><h3>${title}</h3><p>No data yet.</p></div>`;
  const max = Math.max(...items.map(i => i[valKey]), 1);
  // Bars start at 0 width and animate to their target (see animateBars below).
  return `<div class="chart-card"><h3>${title}</h3>` + items.map(i => `<div class="bar-row"><span class="lbl">${esc(i[labelKey])}</span><div class="bar" data-w="${Math.round(100 * i[valKey] / max)}" style="width:0%"></div><span>${i[valKey]}</span></div>`).join('') + '</div>';
}
function animateBars() {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    document.querySelectorAll('#charts .bar').forEach(b => { b.style.width = (b.dataset.w || 0) + '%'; });
  }));
}
async function loadAnalytics() {
  const { ok, d } = await api('/api/analytics');
  if (!ok) return;
  $('analytics').innerHTML = `
    <div class="stat"><b>${d.total_jobs}</b><span>Total jobs</span></div>
    <div class="stat"><b>${d.avg_match_pct}%</b><span>Avg match</span></div>
    <div class="stat"><b>${d.avg_smart_score ?? '—'}</b><span>Avg Smart Score</span></div>
    <div class="stat"><b>${d.avg_trust_score ?? '—'}</b><span>Avg Trust Score</span></div>
    <div class="stat"><b>${d.risky_jobs ?? 0}</b><span>Risky jobs (Trust under 50)</span></div>
    <div class="stat"><b>${d.applied_count}</b><span>Applied / in pipeline</span></div>
    <div class="stat"><b>${d.by_status?.Offer || 0}</b><span>Offers</span></div>`;
  $('analyticsEmpty').hidden = d.total_jobs > 0;
  $('charts').innerHTML =
    barChart('Jobs by source', Object.entries(d.jobs_by_source || {}).map(([source, count]) => ({ source, count })), 'source', 'count') +
    barChart('Top missing skills', d.top_missing_skills || [], 'skill', 'count') +
    barChart('Applications over time', d.applications_over_time || [], 'date', 'count');
  animateBars();
}
async function loadSkillGap() {
  const { ok, d } = await api('/api/skill-gap');
  if (!ok) { $('skillGap').textContent = 'Skill gap unavailable.'; return; }
  $('skillGap').innerHTML = (d.gaps || []).length ? (d.gaps || []).map(g => `
    <div class="gap">
      <b>${esc(g.skill)}</b> ${g.in_profile ? '<span class="chip">on your profile</span>' : '<span class="chip miss">not on your profile yet</span>'}
      <span>— ${g.jobs_needing_it} of ${g.total_jobs} jobs</span>
      ${g.note ? `<p class="hint">${esc(g.note)}</p>` : ''}
      <div>${(g.learning_links || []).map(u => `<a href="${esc(safeUrl(u))}" target="_blank" rel="noopener noreferrer">${esc(u.replace('https://', ''))}</a>`).join('<br>')}</div>
    </div>`).join('') : '<p>No skill gaps detected yet.</p>';
}
/* ---------------- Check a Job (Scam Shield, public) ---------------- */
function renderCheckJob(container) {
  if (!container) return;
  container.innerHTML = `
    <form class="check-job-form">
      <label>Paste the full job post
        <textarea class="cj-text" rows="7" required
          placeholder="Paste the WhatsApp / Instagram job message here — title, company, stipend, contact, everything…"></textarea>
      </label>
      <div class="row">
        <input class="cj-company" type="text" placeholder="Company name (optional)">
        <input class="cj-link" type="url" placeholder="Job link (optional)">
      </div>
      <button type="submit" class="btn-primary cj-btn">Check this job</button>
      <span class="cj-msg"></span>
    </form>
    <div class="cj-result" hidden></div>`;
  const form = container.querySelector('.check-job-form');
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const btn = container.querySelector('.cj-btn');
    const msg = container.querySelector('.cj-msg');
    const result = container.querySelector('.cj-result');
    const body = {
      text: container.querySelector('.cj-text').value,
      company: container.querySelector('.cj-company').value,
      link: container.querySelector('.cj-link').value,
    };
    btn.disabled = true; btn.classList.add('loading');
    msg.textContent = 'Checking…';
    try {
      const { ok, d } = await api('/api/check-job', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      if (!ok) { msg.textContent = d.error || 'Check failed — try again.'; return; }
      msg.textContent = '';
      const band = trustBand(d.trust_score);
      result.innerHTML = `
        <div class="cj-score ${band}">
          <b>${d.trust_score}</b><span>Trust Score</span>
          <p>${esc(d.trust_verdict)}</p>
        </div>
        <div class="cj-bar"><div class="cj-bar-fill ${band}" style="width:${d.trust_score}%"></div></div>
        ${(d.red_flags || []).length ? `<h3>Red flags found</h3><ul class="cj-flags red">`
          + d.red_flags.map(f => `<li><b>${esc(f.flag)}</b> — ${esc(f.detail)}</li>`).join('') + '</ul>'
          : '<p class="cj-none">No red flags found in this post.</p>'}
        ${(d.green_flags || []).length ? `<h3>Good signs</h3><ul class="cj-flags green">`
          + d.green_flags.map(g => `<li>${esc(g.flag)}</li>`).join('') + '</ul>' : ''}
        ${(d.advice || []).map(a => `<p class="cj-advice">${esc(a)}</p>`).join('')}`;
      result.hidden = false;
      result.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } finally { btn.disabled = false; btn.classList.remove('loading'); }
  });
}
renderCheckJob($('checkJobLanding'));
renderCheckJob($('checkJobPage'));

async function loadGuestJobs() {
  const q = new URLSearchParams({ search: ($('guestSearch') || {}).value || '' });
  const { ok, d } = await api('/api/public/jobs?' + q);
  if (!ok) { $('guestJobs').innerHTML = '<p>Jobs could not be loaded right now — please refresh in a minute.</p>'; return; }
  const jobs = d.jobs || [];
  $('guestJobs').innerHTML = jobs.length ? jobs.map(j => `
    <article class="job">
      <h3>${esc(j.title)}</h3>
      <p class="meta">${esc(j.company)} · ${esc(j.location || 'Remote')} · ${esc(j.salary || 'Salary not listed')}</p>
      <p class="meta">Source: ${esc(j.source)} · Posted: ${esc(j.posted_date || '—')}</p>
      ${trustBadge(j)}
      <div class="actions"><a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener noreferrer"><button type="button">View job</button></a></div>
    </article>`).join('')
    : '<p>No jobs match that search yet. Fresh jobs are fetched automatically — check back soon, or create a free account and fetch live jobs.</p>';
}
let _guestTimer;
$('guestSearch').addEventListener('input', () => { clearTimeout(_guestTimer); _guestTimer = setTimeout(loadGuestJobs, 300); });

loadHealth(); checkAuth();
