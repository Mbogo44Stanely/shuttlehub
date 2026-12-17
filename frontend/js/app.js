(() => {
"use strict";

const API = "http://127.0.0.1:8000/api/v1";
const $ = (s, root=document) => root.querySelector(s);
const $$ = (s, root=document) => [...root.querySelectorAll(s)];
const state = {
  user:null, page:"dashboard", csrf:"",
  competitions:[], seasons:[], organisations:[], memberships:[],
  conversations:[], currentConversation:null, notifications:[],
  liveSocket:null, liveMatchId:null, liveMatchMeta:null,
  liveSnapshot:null, livePollTimer:null, liveReconnectTimer:null
};

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[c]));
}
function toast(message) {
  const el=document.createElement("div");
  el.className="toast";el.textContent=message;
  $("#toast-root").append(el);
  setTimeout(()=>el.remove(),3500);
}
function date(value) {
  if(!value) return "Not scheduled";
  const d=new Date(value);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleString();
}
function money(amount,currency="KES") {
  return new Intl.NumberFormat("en-KE",{style:"currency",currency}).format(Number(amount||0));
}
function status(value) {
  const v=String(value||"UNKNOWN");
  return `<span class="status ${escapeHTML(v.toLowerCase())}">${escapeHTML(v.replaceAll("_"," "))}</span>`;
}
function setAuthMessage(message) { $("#auth-message").textContent=message; }
function formObject(form) { return Object.fromEntries(new FormData(form).entries()); }

async function request(path, options={}) {
  const method=(options.method||"GET").toUpperCase();
  const headers={"Accept":"application/json",...(options.headers||{})};
  let body=options.body;
  if(body && typeof body!=="string") {
    headers["Content-Type"]="application/json";
    body=JSON.stringify(body);
  }
  if(!["GET","HEAD","OPTIONS"].includes(method) && state.csrf)
    headers["X-CSRFToken"]=state.csrf;
  const response=await fetch(`${API}${path}`,{
    method,headers,body,credentials:"include"
  });
  const text=await response.text();
  let data=null;
  try { data=text?JSON.parse(text):null; } catch { data=text; }
  if(!response.ok) {
    const detail=data?.detail || data?.message ||
      (typeof data==="object" ? JSON.stringify(data) : data) ||
      `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data;
}
async function getCsrf() {
  const result=await request("/accounts/csrf/");
  state.csrf=result.csrfToken||"";
}
async function loadMe() {
  const data=await request("/accounts/me/");
  state.user=data.user||data;
  return state.user;
}
function showAuth() {
  $("#auth-screen").classList.remove("hidden");
  $("#app").classList.add("hidden");
}
function showApp() {
  $("#auth-screen").classList.add("hidden");
  $("#app").classList.remove("hidden");
  const name=[state.user?.first_name,state.user?.last_name].filter(Boolean).join(" ") || state.user?.email || "Member";
  $("#side-name").textContent=name;
  $("#side-email").textContent=state.user?.email||"";
  const initials=name.split(/\s+/).slice(0,2).map(x=>x[0]).join("").toUpperCase();
  $("#side-avatar").textContent=initials;
  $("#top-avatar").textContent=initials;
  navigate("dashboard");
}

async function login(form) {
  const values=formObject(form);
  await getCsrf();
  await request("/accounts/login/",{method:"POST",body:values});

  // Django rotates the CSRF token during login.
  // Fetch the new token before sending authenticated write requests.
  await getCsrf();

  await loadMe();
  showApp();
}
async function register(form) {
  const values=formObject(form);
  if(values.password!==values.password_confirm) throw new Error("Passwords do not match.");
  await request("/accounts/register/",{method:"POST",body:values});
  toast("Account created. Sign in to continue.");
  switchAuth("login");
  $("#login-form [name=email]").value=values.email;
}
function switchAuth(which) {
  $$(".auth-tab").forEach(b=>b.classList.toggle("active",b.dataset.authTab===which));
  $("#login-form").classList.toggle("hidden",which!=="login");
  $("#register-form").classList.toggle("hidden",which!=="register");
  setAuthMessage("");
}

async function logout() {
  try { await request("/accounts/logout/",{method:"POST",body:{}}); } catch {}
  state.user=null;showAuth();
}
function navigate(page) {
  if(state.page==="live-scoring" && page!=="live-scoring") closeLiveConnection();
  state.page=page;
  $$(".nav-item[data-page]").forEach(b=>b.classList.toggle("active",b.dataset.page===page));
  const label=({dashboard:"Dashboard",competitions:"Competitions","live-scoring":"Live Scoring",teams:"Teams & Universities",players:"Players",messaging:"Messaging",wallet:"Wallet",training:"Training & Events",rankings:"Rankings",community:"Community",reports:"Reports",settings:"Settings",mission:"Our Mission"})[page]||page;
  $("#page-label").textContent=label;
  $("#page-content").innerHTML='<div class="loading">Loading '+escapeHTML(label)+'...</div>';
  const handlers={
    dashboard:renderDashboard,competitions:renderCompetitions,"live-scoring":renderLiveScoring,teams:renderTeams,
    players:renderPlayers,messaging:renderMessaging,wallet:renderWallet,
    training:renderTraining,rankings:renderRankings,community:renderCommunity,
    reports:renderReports,settings:renderSettings,mission:renderMission
  };
  (handlers[page]||renderDashboard)().catch(showPageError);
}
function showPageError(error) {
  $("#page-content").innerHTML=`<div class="panel"><h3>We couldn't load this section</h3><p class="muted">${escapeHTML(error.message)}</p><button class="secondary-btn" onclick="location.reload()">Reload page</button></div>`;
}
function heading(title,subtitle,action="") {
  return `<div class="page-heading"><div><h1>${title}</h1><p>${subtitle}</p></div><div class="actions">${action}</div></div>`;
}
function panel(title,content,action="") {
  return `<section class="panel"><div class="panel-head"><h3>${title}</h3>${action}</div>${content}</section>`;
}
function table(headers,rows,empty="No records available yet.") {
  if(!rows.length) return `<div class="empty">${escapeHTML(empty)}</div>`;
  return `<div class="table-wrap"><table><thead><tr>${headers.map(h=>`<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}
function stat(label,value,foot) {
  return `<div class="stat"><div class="stat-label">${label}</div><div class="stat-value">${escapeHTML(value)}</div><div class="stat-foot">${foot}</div></div>`;
}
function emptyPanel(title,description) {
  return `<div class="empty"><strong>${escapeHTML(title)}</strong>${escapeHTML(description)}</div>`;
}
function modal(title,fields,submitLabel="Save") {
  $("#modal-root").innerHTML=`
    <div class="modal-backdrop" id="modal-backdrop">
      <div class="modal"><h2>${escapeHTML(title)}</h2>
        <form id="dynamic-form">${fields}
          <div class="modal-actions"><button type="button" class="secondary-btn" id="modal-cancel">Cancel</button><button class="primary-btn" type="submit">${escapeHTML(submitLabel)}</button></div>
        </form>
      </div>
    </div>`;
  $("#modal-cancel").onclick=closeModal;
  $("#modal-backdrop").onclick=e=>{if(e.target.id==="modal-backdrop")closeModal();};
}
function closeModal(){ $("#modal-root").innerHTML=""; }
function field(label,name,type="text",required=true,extra="") {
  return `<label>${label}<input name="${name}" type="${type}" ${required?"required":""} ${extra}></label>`;
}
function selectField(label,name,options,required=true) {
  return `<label>${label}<select name="${name}" ${required?"required":""}>${options.map(o=>`<option value="${escapeHTML(o[0])}">${escapeHTML(o[1])}</option>`).join("")}</select></label>`;
}
function bindForm(handler) {
  $("#dynamic-form").onsubmit=async e=>{
    e.preventDefault();
    const button=e.submitter;button.disabled=true;button.textContent="Saving...";
    try { await handler(formObject(e.currentTarget));closeModal();toast("Saved successfully.");navigate(state.page); }
    catch(err){toast(err.message);}
    finally {button.disabled=false;button.textContent="Save";}
  };
}
async function safe(path) {
  try { return await request(path); }
  catch(e) { if(e.message.includes("404")) return []; throw e; }
}
function asArray(data) {
  if(Array.isArray(data))return data;
  return data?.results||data?.data||[];
}

// DASHBOARD
async function renderDashboard() {
  const [competitions,matches,orgs,notifications,wallets]=await Promise.all([
    safe("/sport/competitions/"),safe("/competition-engine/matches/"),
    safe("/organisations/"),safe("/communications/notifications/"),
    safe("/finance/wallets/me/")
  ]);
  const cs=asArray(competitions),ms=asArray(matches),os=asArray(orgs),ns=asArray(notifications),ws=asArray(wallets);
  state.notifications=ns;
  $("#notification-dot").style.display=ns.some(n=>!n.read_at)?"block":"none";
  const upcoming=cs.filter(c=>["REGISTRATION","ONGOING"].includes(c.status)).slice(0,5);
  const matchRows=ms.slice(0,5).map(m=>`<tr><td>${escapeHTML(m.participant_a_name||"TBD")} vs ${escapeHTML(m.participant_b_name||"TBD")}</td><td>${escapeHTML(m.round_name||"")}</td><td>${status(m.status)}</td><td>${date(m.scheduled_at)}</td></tr>`);
  $("#page-content").innerHTML=`
    <section class="hero"><div><p class="eyebrow">YOUR COMMUNITY. YOUR COURT.</p><h2>Welcome back, ${escapeHTML(state.user?.first_name||"Player")}.</h2><p>Find your next competition, connect with your team and keep your badminton journey moving.</p><button class="primary-btn" data-go="competitions">Explore competitions</button></div><div class="hero-art">🏸</div></section>
    <div class="stats-grid">
      ${stat("Competitions",cs.length,"Available in the platform")}
      ${stat("Matches",ms.length,"Competition engine records")}
      ${stat("Organisations",os.length,"Teams and institutions")}
      ${stat("Wallets",ws.length,"Your active player wallets")}
    </div>
    <div class="content-grid">
      <div>${panel("Upcoming competitions",upcoming.length?upcoming.map(c=>`<div class="list-row"><div><strong>${escapeHTML(c.name)}</strong><small>${escapeHTML(c.venue||"Venue to be announced")} · ${date(c.starts_at)}</small></div>${status(c.status)}</div>`).join(""):emptyPanel("No competitions listed","Competitions will appear here when they are created."),'<button class="secondary-btn" data-go="competitions">View all</button>')}
      ${panel("Recent matches",table(["MATCH","ROUND","STATUS","SCHEDULE"],matchRows,"No competition-engine matches yet."))}</div>
      <div>${panel("Quick actions",`<div class="quick-grid"><button data-go="competitions"><span>🏆</span>Competitions</button><button data-go="teams"><span>🏫</span>Find a team</button><button data-go="training"><span>🏸</span>Training</button><button data-go="messaging"><span>✉</span>Messages</button></div>`)}
      ${panel("Notifications",ns.slice(0,4).map(n=>`<div class="list-row"><div><strong>${escapeHTML(n.title)}</strong><small>${escapeHTML(n.body)}</small></div>${n.read_at?"":"●"}</div>`).join("")||emptyPanel("All quiet here","New notifications will appear here."))}</div>
    </div>`;
  $$("[data-go]").forEach(b=>b.onclick=()=>navigate(b.dataset.go));
}

// COMPETITIONS
async function renderCompetitions() {
  const [comps,seasons,entries,matches]=await Promise.all([
    request("/sport/competitions/"),safe("/sport/seasons/"),
    safe("/sport/competition-entries/"),safe("/competition-engine/matches/")
  ]);
  state.competitions=asArray(comps);state.seasons=asArray(seasons);
  const rows=state.competitions.map(c=>`<tr><td><strong>${escapeHTML(c.name)}</strong><br><small>${escapeHTML(c.venue||"Venue TBA")}</small></td><td>${escapeHTML(c.county||"")}</td><td>${date(c.starts_at)}</td><td>${money(c.entry_fee)}</td><td>${status(c.status)}</td><td><div class="competition-actions"><button class="secondary-btn" data-manage="${c.id}">Manage</button><button class="secondary-btn" data-team-bracket="${c.id}" data-competition-name="${escapeHTML(c.name)}">Team bracket</button></div></td></tr>`);
  const seasonAction = (state.user?.is_staff || state.user?.is_superuser)
    ? '<button class="secondary-btn" id="create-season">+ Create season</button>'
    : '';
  $("#page-content").innerHTML=heading("Competitions","Discover tournaments, register and follow the action.",seasonAction+'<button class="primary-btn" id="create-competition">+ Create competition</button>')+
    panel("Competition calendar",table(["COMPETITION","COUNTY","STARTS","ENTRY FEE","STATUS",""],rows,"No competitions have been created yet."))+
    panel("Your competition entries",table(["COMPETITION","CATEGORY","STATUS"],asArray(entries).map(e=>`<tr><td>${escapeHTML(e.competition)}</td><td>${escapeHTML(e.category)}</td><td>${status(e.entry_status)}</td></tr>`),"You have not entered a competition."));
  $("#create-competition").onclick=()=>createCompetition();
  const createSeasonButton = $("#create-season");
  if(createSeasonButton) createSeasonButton.onclick=()=>createSeason();
  $$("[data-manage]").forEach(b=>b.onclick=()=>manageCompetition(b.dataset.manage));
  $$("[data-team-bracket]").forEach(b=>b.onclick=()=>viewTeamBracket(b.dataset.teamBracket,b.dataset.competitionName));
}

function createSeason() {
  if(!state.user?.is_staff && !state.user?.is_superuser) {
    toast("Only platform staff can create seasons.");
    return;
  }

  modal(
    "Create season",
    field("Season name","name")+
    field("Starts on","starts_on","date")+
    field("Ends on","ends_on","date"),
    "Create season"
  );

  bindForm(async values=>{
    if(values.ends_on < values.starts_on) {
      throw new Error("Season end date cannot be before its start date.");
    }

    await request("/sport/seasons/",{
      method:"POST",
      body:{
        name:values.name.trim(),
        starts_on:values.starts_on,
        ends_on:values.ends_on
      }
    });
  });
}

function createCompetition() {
  if(!state.seasons.length) {
    toast(
      state.user?.is_staff || state.user?.is_superuser
        ? "Create a season first using the Create season button."
        : "No seasons are available yet. Please ask platform staff to create one."
    );
    return;
  }
  modal("Create competition",field("Competition name","name")+selectField("Season","season",state.seasons.map(s=>[s.id,s.name]))+field("Venue","venue", "text",false)+field("County","county","text",false)+field("Start date and time","starts_at","datetime-local")+field("End date and time","ends_at","datetime-local")+field("Registration deadline","registration_deadline","datetime-local",false)+field("Entry fee (KES)","entry_fee","number",true,'min="0" step="0.01"')+selectField("Status","status",[["DRAFT","Draft"],["REGISTRATION","Registration open"]])+`<label>Description<textarea name="description"></textarea></label>`);
  bindForm(async v=>{
    for(const k of ["starts_at","ends_at","registration_deadline"])if(v[k])v[k]=new Date(v[k]).toISOString();
    await request("/sport/competitions/",{method:"POST",body:v});
  });
}
async function manageCompetition(id) {
  try {
    const [divisions,entries,events,courts]=await Promise.all([
      request(`/competition-engine/competitions/${id}/divisions/`),
      request("/sport/competition-entries/"),
      request(`/competition-engine/competitions/${id}/events/`),
      request(`/competition-engine/competitions/${id}/courts/`)
    ]);
    const ds=asArray(divisions),es=asArray(entries);
    modal("Competition management",`
      <p class="muted">Create divisions, generate draws and manage this competition.</p>
      <div class="list-row"><strong>Divisions</strong><span>${ds.length}</span></div>
      ${ds.map(d=>`<div class="list-row"><div><strong>${escapeHTML(d.name)}</strong><small>${escapeHTML(d.format)} · ${escapeHTML(d.status)}</small></div><button type="button" class="secondary-btn" data-draw="${d.id}">Generate draw</button></div>`).join("")}
      <button type="button" id="add-division" class="secondary-btn">+ Add division</button>
      <div class="list-row"><strong>Available entry records</strong><span>${es.length}</span></div>
      <div class="list-row"><strong>Competition events</strong><span>${asArray(events).length}</span></div>
      <div class="list-row"><strong>Courts</strong><span>${asArray(courts).length}</span></div>
    `,"Close");
    $("#dynamic-form").onsubmit=e=>{e.preventDefault();closeModal();};
    $$("[data-draw]").forEach(b=>b.onclick=async()=>{
      if(!confirm("Generate this division draw? This action may lock the draw."))return;
      try{await request(`/competition-engine/divisions/${b.dataset.draw}/generate-draw/`,{method:"POST",body:{}});toast("Draw generated.");closeModal();navigate("competitions");}
      catch(err){toast(err.message);}
    });
    $("#add-division").onclick=()=>createDivision(id);
  } catch(e){toast(e.message);}
}

async function viewTeamBracket(competitionId, competitionName) {
  modal(
    `Team knockout bracket · ${competitionName}`,
    `<div id="team-bracket-content"><div class="loading">Loading team bracket...</div></div>
     <div class="bracket-toolbar">
       <small class="muted">Live data from the team competition engine</small>
       <button type="button" class="secondary-btn" id="refresh-team-bracket">Refresh</button>
     </div>`,
    "Close"
  );

  const modalElement = $(".modal");
  if (modalElement) modalElement.classList.add("bracket-modal");

  $("#dynamic-form").onsubmit = event => {
    event.preventDefault();
    closeModal();
  };

  $("#refresh-team-bracket").onclick = () => loadTeamBracket(competitionId);
  await loadTeamBracket(competitionId);
}

async function loadTeamBracket(competitionId) {
  const target = $("#team-bracket-content");
  if (!target) return;

  target.innerHTML = '<div class="loading">Loading team bracket...</div>';

  try {
    const data = await request(
      `/team-competitions/competitions/${encodeURIComponent(competitionId)}/knockout-bracket/`
    );

    const rounds = Array.isArray(data.rounds) ? data.rounds : [];

    if (!data.bracket_available || !rounds.length) {
      target.innerHTML = emptyPanel(
        "No knockout bracket yet",
        "The bracket appears after pool qualification generates its first knockout round."
      );
      return;
    }

    const totalTies = rounds.reduce(
      (sum, round) => sum + Number(round.total_ties || 0), 0
    );
    const completedTies = rounds.reduce(
      (sum, round) => sum + Number(round.completed_ties || 0), 0
    );

    target.innerHTML = `
      <div class="bracket-summary">
        <span>${Number(data.total_rounds || rounds.length)} rounds</span>
        <span>${totalTies} ties</span>
        <span>${completedTies} completed</span>
      </div>

      <div class="team-bracket-rounds">
        ${rounds.map(round => `
          <section class="team-bracket-round">
            <div class="team-bracket-round-head">
              <h3>${escapeHTML(round.label || `Round ${round.round}`)}</h3>
              <small>${Number(round.completed_ties || 0)} / ${Number(round.total_ties || 0)} completed</small>
            </div>

            ${(round.ties || []).map(tie => {
              const teamA = tie.team_a_name || tie.team_a?.name || "TBD";
              const teamB = tie.team_b_name || tie.team_b?.name || "TBD";
              const matches = Array.isArray(tie.matches) ? tie.matches : [];
              const score = `${Number(tie.wins_a || 0)} - ${Number(tie.wins_b || 0)}`;

              return `
                <article class="team-bracket-tie">
                  <div class="team-bracket-tie-meta">
                    <small>${escapeHTML(tie.stage_name || `Tie ${tie.bracket_position || ""}`)}</small>
                    ${status(tie.status)}
                  </div>

                  <div class="team-bracket-team-row">
                    <strong>${escapeHTML(teamA)}</strong>
                    <strong class="team-bracket-score">${escapeHTML(score)}</strong>
                  </div>

                  <div class="team-bracket-team-row">
                    <strong>${escapeHTML(teamB)}</strong>
                    <span class="team-bracket-score-placeholder"></span>
                  </div>

                  ${tie.winner_name
                    ? `<p class="team-bracket-winner">Winner: ${escapeHTML(tie.winner_name)}</p>`
                    : ""}

                  ${matches.length ? `
                    <div class="team-bracket-matches">
                      ${matches.map(match => `
                        <div>
                          <span>${escapeHTML(String(
                            match.match_type || match.match_type_display || "Tie match"
                          ).replaceAll("_", " "))}</span>
                          <strong>${escapeHTML(
                            match.score_summary || match.status || "Pending"
                          )}</strong>
                        </div>
                      `).join("")}
                    </div>
                  ` : `<small class="muted">Individual tie matches have not been added.</small>`}
                </article>
              `;
            }).join("") || emptyPanel(
              "No ties in this round",
              "Ties will appear when this round is generated."
            )}
          </section>
        `).join("")}
      </div>
    `;
  } catch (error) {
    target.innerHTML = `
      <div class="bracket-error">
        <strong>Bracket unavailable</strong>
        <p>${escapeHTML(error.message)}</p>
        <small>Access follows the competition's current manager permissions.</small>
      </div>
    `;
  }
}

function createDivision(competitionId) {
  modal("Create competition division",field("Division name","name")+field("Entry category key (must match approved entry category)","category_key")+selectField("Format","format",[["KNOCKOUT","Single elimination"],["ROUND_ROBIN","Round robin"]])+field("Best of (odd number)","best_of","number",true,'value="3" min="1" step="2"')+field("Points to win","points_to_win","number",true,'value="21" min="1"')+field("Win by","win_by","number",true,'value="2" min="1"')+field("Cap points","cap_points","number",true,'value="30" min="1"'));
  bindForm(v=>request(`/competition-engine/competitions/${competitionId}/divisions/`,{method:"POST",body:{...v,competition:competitionId,best_of:+v.best_of,points_to_win:+v.points_to_win,win_by:+v.win_by,cap_points:+v.cap_points}}));
}

// TEAMS AND ORGANISATIONS
async function renderTeams() {
  const [orgs,memberships,affiliations]=await Promise.all([
    request("/organisations/"),request("/memberships/"),request("/memberships/affiliations/")
  ]);
  state.organisations=asArray(orgs);state.memberships=asArray(memberships);
  const rows=state.organisations.map(o=>`<tr><td><strong>${escapeHTML(o.name)}</strong></td><td>${escapeHTML(o.organisation_type)}</td><td>${escapeHTML([o.town,o.county].filter(Boolean).join(", "))}</td><td>${status(o.status)}</td></tr>`);
  $("#page-content").innerHTML=heading("Teams & Universities","Explore organisations and manage your affiliations.",'<button class="primary-btn" id="add-organisation">+ Register organisation</button>')+
    panel("Organisations",table(["NAME","TYPE","LOCATION","STATUS"],rows,"No organisations have been registered."))+
    `<div class="content-grid">${panel("Your memberships",asArray(memberships).map(m=>`<div class="list-row"><div><strong>${escapeHTML(m.membership_type)} membership</strong><small>${escapeHTML(m.organisation||"Individual membership")}</small></div>${status(m.status)}</div>`).join("")||emptyPanel("No membership yet","Apply for a membership to get connected."),'<button class="secondary-btn" id="apply-membership">Apply</button>')}${panel("Your affiliations",asArray(affiliations).map(a=>`<div class="list-row"><strong>${escapeHTML(a.organisation)}</strong>${status(a.status)}</div>`).join("")||emptyPanel("No affiliations yet","University and team affiliations appear here."),'<button class="secondary-btn" id="apply-affiliation">Request affiliation</button>')}</div>`;
  $("#add-organisation").onclick=()=>createOrganisation();
  $("#apply-membership").onclick=()=>createMembership();
  $("#apply-affiliation").onclick=()=>createAffiliation();
}
function createOrganisation(){
  modal("Register an organisation",field("Name","name")+field("URL slug","slug")+selectField("Organisation type","organisation_type",[["UNIVERSITY","University"],["CLUB","Club"],["TEAM","Team"],["REGION","Regional community"]])+field("County","county", "text",false)+field("Town","town","text",false)+field("Contact email","email","email",false)+field("Phone number","phone_number","tel",false)+`<label>Description<textarea name="description"></textarea></label>`);
  bindForm(v=>request("/organisations/",{method:"POST",body:v}));
}
function createMembership(){
  modal("Apply for membership",selectField("Membership type","membership_type",[["INDIVIDUAL","Individual"],["INSTITUTIONAL","Institutional"]])+selectField("Organisation (required for institutional)", "organisation",state.organisations.map(o=>[o.id,o.name]),false));
  bindForm(v=>request("/memberships/",{method:"POST",body:{...v,organisation:v.organisation||null}}));
}
function createAffiliation(){
  modal("Request an affiliation",selectField("Organisation","organisation",state.organisations.map(o=>[o.id,o.name])));
  bindForm(v=>request("/memberships/affiliations/",{method:"POST",body:v}));
}

// PLAYER PROFILE
async function renderPlayers(){
  const [profile,me]=await Promise.all([request("/sport/profile/"),request("/accounts/me/")]);
  const p=profile||{};
  $("#page-content").innerHTML=heading("Players","Your player identity and playing profile.",'<button class="primary-btn" id="edit-profile">Edit profile</button>')+
  `<div class="content-grid"><div class="panel"><div class="panel-head"><h3>Player profile</h3>${status(p.playing_level||"BEGINNER")}</div><h2>${escapeHTML(p.display_name||state.user?.first_name||"Your profile")}</h2><p class="muted">${escapeHTML(p.bio||"Add a short introduction to your player profile.")}</p><div class="list-row"><span>County</span><strong>${escapeHTML(p.county||"Not set")}</strong></div><div class="list-row"><span>Town</span><strong>${escapeHTML(p.town||"Not set")}</strong></div><div class="list-row"><span>Dominant hand</span><strong>${escapeHTML(p.dominant_hand||"Not set")}</strong></div><div class="list-row"><span>Gender</span><strong>${escapeHTML(p.gender||"Not set")}</strong></div><div class="list-row"><span>Available for selection</span><strong>${p.is_available_for_selection?"Yes":"No"}</strong></div></div><div class="panel"><h3>Account details</h3><div class="list-row"><span>Name</span><strong>${escapeHTML([me.user?.first_name,me.user?.last_name].filter(Boolean).join(" "))}</strong></div><div class="list-row"><span>Email</span><strong>${escapeHTML(me.user?.email||"")}</strong></div><div class="list-row"><span>Phone</span><strong>${escapeHTML(me.user?.phone_number||"Not set")}</strong></div><p class="muted">The player directory is not yet exposed as a public API endpoint. This section currently manages your own profile.</p></div></div>`;
  $("#edit-profile").onclick=()=>editProfile(p);
}
function editProfile(p){
  modal("Update player profile",field("Display name","display_name","text",false,`value="${escapeHTML(p.display_name||"")}"`)+field("Date of birth","date_of_birth","date",false,`value="${escapeHTML(p.date_of_birth||"")}"`)+selectField("Gender","gender",[["","Not specified"],["MALE","Male"],["FEMALE","Female"],["OTHER","Other"],["PREFER_NOT","Prefer not to say"]],false)+field("County","county","text",false,`value="${escapeHTML(p.county||"")}"`)+field("Town","town","text",false,`value="${escapeHTML(p.town||"")}"`)+selectField("Playing level","playing_level",[["BEGINNER","Beginner"],["INTERMEDIATE","Intermediate"],["ADVANCED","Advanced"],["ELITE","Elite"]])+selectField("Dominant hand","dominant_hand",[["","Not specified"],["RIGHT","Right"],["LEFT","Left"]],false)+`<label>Bio<textarea name="bio">${escapeHTML(p.bio||"")}</textarea></label>`+`<label>Emergency contact name<input name="emergency_contact_name" value="${escapeHTML(p.emergency_contact_name||"")}"></label>`+`<label>Emergency contact phone<input name="emergency_contact_phone" value="${escapeHTML(p.emergency_contact_phone||"")}"></label>`+`<label><span>Available for selection</span><select name="is_available_for_selection"><option value="true">Yes</option><option value="false">No</option></select></label>`);
  bindForm(v=>request("/sport/profile/",{method:"PATCH",body:{...v,is_available_for_selection:v.is_available_for_selection==="true"}}));
}

// MESSAGING
async function renderMessaging(){
  const [conversations,announcements,notifications]=await Promise.all([
    request("/communications/conversations/"),request("/communications/announcements/"),request("/communications/notifications/")
  ]);
  state.conversations=asArray(conversations);state.notifications=asArray(notifications);
  const convoRows=state.conversations.map(c=>`<button class="list-row conversation-pick" data-conversation="${c.id}" style="width:100%;background:none;border:0;color:inherit;text-align:left"><div><strong>${escapeHTML(c.title||c.kind+" conversation")}</strong><small>${escapeHTML(c.kind)}</small></div>›</button>`).join("");
  $("#page-content").innerHTML=heading("Messaging","Private conversations, team communication and community updates.",'<button class="primary-btn" id="new-conversation">+ New conversation</button>')+
    `<div class="message-layout"><section class="panel message-list"><div class="panel-head"><h3>Conversations</h3></div>${convoRows||emptyPanel("No conversations yet","Start a conversation when you have participants available.")}</section><section class="panel"><div id="message-thread">${emptyPanel("Choose a conversation","Select a conversation to view its messages.")}</div></section></div>`+
    `<div class="content-grid">${panel("Announcements",asArray(announcements).map(a=>`<div class="list-row"><div><strong>${escapeHTML(a.title)}</strong><small>${escapeHTML(a.body)}</small></div></div>`).join("")||emptyPanel("No announcements","Published announcements will appear here."))}${panel("Notifications",asArray(notifications).map(n=>`<div class="list-row"><div><strong>${escapeHTML(n.title)}</strong><small>${escapeHTML(n.body)}</small></div>${n.read_at?"":`<button class="secondary-btn" data-read="${n.id}">Mark read</button>`}</div>`).join("")||emptyPanel("No notifications","You're all caught up."))}</div>`;
  $("#new-conversation").onclick=createConversation;
  $$("[data-conversation]").forEach(b=>b.onclick=()=>openConversation(b.dataset.conversation));
  $$("[data-read]").forEach(b=>b.onclick=async()=>{try{await request(`/communications/notifications/${b.dataset.read}/read/`,{method:"PATCH",body:{}});navigate("messaging");}catch(e){toast(e.message);}});
}
function createConversation(){
  modal("Start a conversation",field("Conversation title","title","text",false)+selectField("Conversation type","kind",[["DIRECT","Direct"],["GROUP","Group"],["TEAM","Team"]]));
  bindForm(v=>request("/communications/conversations/",{method:"POST",body:v}));
}
async function openConversation(id){
  state.currentConversation=id;
  const messages=asArray(await request(`/communications/conversations/${id}/messages/`));
  const thread=$("#message-thread");
  thread.innerHTML=`<div class="panel-head"><h3>Conversation</h3></div><div id="message-scroll">${messages.map(m=>`<div class="message-bubble ${m.sender===state.user?.id?"mine":""}">${escapeHTML(m.body)}<small style="display:block;color:#aaa;margin-top:6px">${date(m.created_at)}</small></div>`).join("")||emptyPanel("No messages yet","Send the first message.")}</div><form id="message-send" class="message-compose"><input name="body" placeholder="Write a message..." required><button class="primary-btn">Send</button></form>`;
  $("#message-send").onsubmit=async e=>{e.preventDefault();const body=new FormData(e.currentTarget).get("body");try{await request(`/communications/conversations/${id}/messages/`,{method:"POST",body:{body}});await openConversation(id);}catch(err){toast(err.message);}};
}

// WALLET
async function renderWallet(){
  const [wallets,transactions]=await Promise.all([request("/finance/wallets/me/"),request("/finance/wallets/me/transactions/")]);
  const ws=asArray(wallets),ts=asArray(transactions);
  $("#page-content").innerHTML=heading("Wallet","Your wallet records and transaction history.")+
    `<div class="stats-grid">${stat("Wallet accounts",ws.length,"Active player wallets")}${stat("Transactions",ts.length,"Recorded transactions")}${stat("Completed",ts.filter(t=>t.status==="COMPLETED").length,"Completed records")}${stat("Pending",ts.filter(t=>t.status==="PENDING").length,"Pending records")}</div>`+
    panel("Your wallets",ws.map(w=>`<div class="list-row"><div><strong>${escapeHTML(w.owner_type)} wallet</strong><small>${escapeHTML(w.currency)} · Created ${date(w.created_at)}</small></div>${status(w.is_active?"ACTIVE":"INACTIVE")}</div>`).join("")||emptyPanel("No wallet created","A wallet will appear when one has been provisioned for your account."))+
    panel("Transaction history",table(["REFERENCE","TYPE","DESCRIPTION","AMOUNT","STATUS","DATE"],ts.map(t=>`<tr><td>${escapeHTML(t.reference)}</td><td>${escapeHTML(t.transaction_type)}</td><td>${escapeHTML(t.description)}</td><td>${money(t.amount,t.currency)}</td><td>${status(t.status)}</td><td>${date(t.created_at)}</td></tr>`),"No transactions recorded."))+
    `<p class="muted">Payment processing is not enabled in this release. No M-Pesa, bank or card payments can be initiated from this screen.</p>`;
}

// TRAINING
async function renderTraining(){
  const [sessions,attendance]=await Promise.all([request("/sport/training-sessions/"),request("/sport/training-attendance/")]);
  $("#page-content").innerHTML=heading("Training & Events","Training sessions and your attendance records.",'<button class="primary-btn" id="new-session">+ Create session</button>')+
    panel("Training schedule",table(["SESSION","TYPE","VENUE","STARTS","ENDS"],asArray(sessions).map(s=>`<tr><td><strong>${escapeHTML(s.title)}</strong><br>${escapeHTML(s.description||"")}</td><td>${escapeHTML(s.session_type)}</td><td>${escapeHTML(s.venue)}</td><td>${date(s.starts_at)}</td><td>${date(s.ends_at)}</td></tr>`),"No training sessions scheduled."))+
    panel("Your attendance",table(["SESSION","STATUS","NOTES"],asArray(attendance).map(a=>`<tr><td>${escapeHTML(a.session)}</td><td>${status(a.status)}</td><td>${escapeHTML(a.notes)}</td></tr>`),"No attendance records."));
  $("#new-session").onclick=()=>{
    modal("Create training session",field("Title","title")+selectField("Session type","session_type",[["FITNESS","Fitness"],["TECHNICAL","Technical"],["TACTICAL","Tactical"],["MATCH_PLAY","Match play"],["OTHER","Other"]])+field("Venue","venue","text",false)+field("Starts at","starts_at","datetime-local")+field("Ends at","ends_at","datetime-local")+field("Capacity","capacity","number",false)+`<label>Description<textarea name="description"></textarea></label>`);
    bindForm(v=>{v.starts_at=new Date(v.starts_at).toISOString();v.ends_at=new Date(v.ends_at).toISOString();v.capacity=v.capacity?Number(v.capacity):null;return request("/sport/training-sessions/",{method:"POST",body:v});});
  };
}

// RANKINGS / DRAWS
async function renderRankings(){
  const comps=asArray(await request("/sport/competitions/"));
  const rows=[];
  for(const c of comps){
    try{
      const divisions=asArray(await request(`/competition-engine/competitions/${c.id}/divisions/`));
      divisions.forEach(d=>rows.push({competition:c.name,division:d.name,id:d.id,format:d.format,status:d.status}));
    }catch{}
  }
  $("#page-content").innerHTML=heading("Rankings & Standings","Competition draws, match progress and round-robin standings.")+
    panel("Competition divisions",table(["COMPETITION","DIVISION","FORMAT","STATUS","ACTION"],rows.map(d=>`<tr><td>${escapeHTML(d.competition)}</td><td>${escapeHTML(d.division)}</td><td>${escapeHTML(d.format)}</td><td>${status(d.status)}</td><td><button class="secondary-btn" data-view-draw="${d.id}">View draw</button> <button class="secondary-btn" data-standings="${d.id}">Standings</button></td></tr>`),"No competition divisions have been created."));
  $$("[data-view-draw]").forEach(b=>b.onclick=()=>viewDraw(b.dataset.viewDraw));
  $$("[data-standings]").forEach(b=>b.onclick=()=>viewStandings(b.dataset.standings));
}
async function viewDraw(id){
  try{
    const data=await request(`/competition-engine/divisions/${id}/draw/`);
    const rounds=data.rounds||[];
    modal("Competition draw",rounds.map(r=>`<h3>${escapeHTML(r.round.name)}</h3>${(r.matches||[]).map(m=>`<div class="list-row"><div><strong>${escapeHTML(m.participant_a_name||"BYE / TBD")} vs ${escapeHTML(m.participant_b_name||"TBD")}</strong><small>${escapeHTML(m.court_name||"Court TBA")} · ${escapeHTML(m.status)}</small></div>${m.games?.map(g=>`${g.score_a}-${g.score_b}`).join(", ")||""}</div>`).join("")}`).join("")||emptyPanel("Draw not generated","Generate the draw from the competition management screen."));
    $("#dynamic-form").onsubmit=e=>{e.preventDefault();closeModal();};
  }catch(e){toast(e.message);}
}
async function viewStandings(id){
  try{
    const rows=asArray(await request(`/competition-engine/divisions/${id}/standings/`));
    modal("Round-robin standings",table(["RANK","PLAYER / TEAM","PLAYED","WON","LOST","POINT DIFF."],rows.map(r=>`<tr><td>${r.rank}</td><td>${escapeHTML(r.name)}</td><td>${r.played}</td><td>${r.won}</td><td>${r.lost}</td><td>${r.point_difference}</td></tr>`),"Standings are available for round-robin divisions only."));
    $("#dynamic-form").onsubmit=e=>{e.preventDefault();closeModal();};
  }catch(e){toast(e.message);}
}


// LIVE SCORING
async function renderLiveScoring() {
  closeLiveConnection();

  $("#page-content").innerHTML =
    heading(
      "Live Scoring",
      "Follow matches in real time or operate an authorised umpire scoreboard."
    ) +
    `<div class="live-toolbar">
       <div>
         <span class="live-indicator"></span>
         <strong>Match centre</strong>
         <small>Live scores update automatically when connected.</small>
       </div>
       <button class="secondary-btn" id="refresh-live-matches">Refresh matches</button>
     </div>
     <div id="live-match-list" class="live-match-list">
       <div class="loading">Loading matches...</div>
     </div>
     <div id="live-match-detail"></div>`;

  $("#refresh-live-matches").onclick = loadLiveMatches;
  await loadLiveMatches();
}

async function loadLiveMatches() {
  const container = $("#live-match-list");
  if (!container) return;

  container.innerHTML = '<div class="loading">Loading matches...</div>';

  try {
    const data = await request("/competition-engine/matches/");
    const matches = asArray(data);

    if (!matches.length) {
      container.innerHTML =
        `<div class="panel">${emptyPanel(
          "No matches available",
          "Create a competition division and generate its draw before starting live scoring."
        )}</div>`;
      return;
    }

    container.innerHTML = matches.map(match => {
      const id = match.id || match.match_id || match.uuid;
      const sideA = match.participant_a_name || match.side_a || "TBD";
      const sideB = match.participant_b_name || match.side_b || "TBD";
      const label = match.label || match.round_name || "Competition match";

      if (!id) return "";

      return `
        <article class="live-match-card">
          <div class="live-match-info">
            <small>${escapeHTML(label)}</small>
            <strong>${escapeHTML(sideA)} <span>vs</span> ${escapeHTML(sideB)}</strong>
            <small>${escapeHTML(match.status || "SCHEDULED")} · ${date(match.scheduled_at)}</small>
          </div>
          <button class="primary-btn"
            data-open-live="${escapeHTML(id)}"
            data-side-a="${escapeHTML(sideA)}"
            data-side-b="${escapeHTML(sideB)}"
            data-label="${escapeHTML(label)}">
            Open scoreboard
          </button>
        </article>`;
    }).join("") || `<div class="panel">${emptyPanel(
      "No usable match records",
      "The match list did not contain match identifiers."
    )}</div>`;

    $$("[data-open-live]", container).forEach(button => {
      button.onclick = () => openLiveMatch(
        button.dataset.openLive,
        {
          sideA: button.dataset.sideA,
          sideB: button.dataset.sideB,
          label: button.dataset.label
        }
      );
    });
  } catch (error) {
    container.innerHTML =
      `<div class="panel"><p class="muted">${escapeHTML(error.message)}</p></div>`;
  }
}

function closeLiveConnection() {
  if (state.livePollTimer) clearInterval(state.livePollTimer);
  if (state.liveReconnectTimer) clearTimeout(state.liveReconnectTimer);

  state.livePollTimer = null;
  state.liveReconnectTimer = null;

  const socket = state.liveSocket;
  state.liveSocket = null;

  if (socket) {
    socket.onclose = null;
    socket.onerror = null;
    socket.onmessage = null;
    try { socket.close(); } catch {}
  }

  state.liveMatchId = null;
  state.liveMatchMeta = null;
  state.liveSnapshot = null;
}

async function openLiveMatch(matchId, meta = {}) {
  closeLiveConnection();

  state.liveMatchId = matchId;
  state.liveMatchMeta = meta;

  const detail = $("#live-match-detail");
  if (!detail) return;

  detail.innerHTML = `
    <section class="panel live-score-panel">
      <div class="panel-head">
        <h3>${escapeHTML(meta.label || "Live match scoreboard")}</h3>
        <span class="live-connection" id="live-connection">Connecting...</span>
      </div>
      <div id="live-scoreboard" class="loading">Retrieving match state...</div>
    </section>`;

  try {
    const snapshot = await request(
      `/competition-engine/matches/${encodeURIComponent(matchId)}/live/`
    );

    if (state.liveMatchId !== matchId) return;

    renderLiveScoreboard(snapshot);
    connectLiveSocket(matchId);
  } catch (error) {
    detail.innerHTML =
      `<section class="panel"><p class="muted">${escapeHTML(error.message)}</p></section>`;
    toast(error.message);
  }
}

function renderLiveScoreboard(snapshot) {
  if (!snapshot || !state.liveMatchId) return;

  state.liveSnapshot = snapshot;

  const target = $("#live-scoreboard");
  if (!target) return;

  const sideA = snapshot.side_a ||
    snapshot.participant_a_name ||
    state.liveMatchMeta?.sideA || "Side A";

  const sideB = snapshot.side_b ||
    snapshot.participant_b_name ||
    state.liveMatchMeta?.sideB || "Side B";

  const statusValue = snapshot.status || "NOT_STARTED";
  const live = statusValue === "LIVE";
  const completed = statusValue === "COMPLETED";
  const canStart = ["NOT_STARTED", "READY"].includes(statusValue);

  const games = Array.isArray(snapshot.completed_games)
    ? snapshot.completed_games
    : [];

  const gameHistory = games.length
    ? `<div class="live-game-history">
         <strong>Completed games</strong>
         <div>${games.map((game, index) => {
           const a = game.score_a ?? game.a ?? "?";
           const b = game.score_b ?? game.b ?? "?";
           return `<span>Game ${game.game_number || index + 1}: ${escapeHTML(a)} - ${escapeHTML(b)}</span>`;
         }).join("")}</div>
       </div>`
    : "";

  const server = snapshot.server_side === "A"
    ? sideA
    : snapshot.server_side === "B"
      ? sideB
      : "Not recorded";

  target.innerHTML = `
    <div class="live-status-row">
      <span class="live-status ${live ? "is-live" : completed ? "is-complete" : ""}">
        ${escapeHTML(statusValue.replaceAll("_", " "))}
      </span>
      <span>Match: ${escapeHTML(snapshot.match_status || "Pending")}</span>
    </div>

    <div class="live-scoreboard">
      <div class="live-side">
        <small>HOME / SIDE A</small>
        <h2>${escapeHTML(sideA)}</h2>
        <div class="live-games">${Number(snapshot.games_a || 0)}</div>
        <div class="live-points">${Number(snapshot.score_a || 0)}</div>
        <small>GAME WINS · POINTS</small>
      </div>

      <div class="live-score-divider">VS</div>

      <div class="live-side">
        <small>AWAY / SIDE B</small>
        <h2>${escapeHTML(sideB)}</h2>
        <div class="live-games">${Number(snapshot.games_b || 0)}</div>
        <div class="live-points">${Number(snapshot.score_b || 0)}</div>
        <small>GAME WINS · POINTS</small>
      </div>
    </div>

    <div class="live-match-meta">
      <span>Current game <strong>${Number(snapshot.current_game || 1)}</strong></span>
      <span>Server <strong>${escapeHTML(server)}</strong></span>
      <span>Version <strong>${Number(snapshot.version || 0)}</strong></span>
    </div>

    ${gameHistory}

    <div class="live-umpire-controls">
      <h3>Umpire controls</h3>
      <p class="muted">Only authorised competition officials can change the score.</p>

      ${canStart ? `
        <button class="primary-btn live-start" data-live-action="start">
          Start match
        </button>` : ""}

      ${live ? `
        <div class="live-point-controls">
          <button class="live-point-btn side-a" data-live-action="A">
            +1 ${escapeHTML(sideA)}
          </button>
          <button class="live-point-btn side-b" data-live-action="B">
            +1 ${escapeHTML(sideB)}
          </button>
        </div>` : ""}

      ${completed ? `
        <p class="live-complete-message">Match completed. Final result has been recorded.</p>
      ` : ""}

      ${!live && !canStart && !completed ? `
        <p class="muted">This match is not currently accepting points.</p>
      ` : ""}
    </div>

    <div class="live-last-updated">
      Last updated: ${escapeHTML(date(snapshot.updated_at))}
    </div>`;

  $$("[data-live-action]", target).forEach(button => {
    button.onclick = () => performLiveAction(button.dataset.liveAction, button);
  });
}

async function performLiveAction(action, button) {
  const matchId = state.liveMatchId;
  if (!matchId || button.disabled) return;

  button.disabled = true;
  const originalText = button.textContent;
  button.textContent = action === "start" ? "Starting..." : "Updating...";

  try {
    let path;
    let body = {};

    if (action === "start") {
      path = `/competition-engine/matches/${encodeURIComponent(matchId)}/live/start/`;
    } else {
      path = `/competition-engine/matches/${encodeURIComponent(matchId)}/live/point/`;
      body = { side: action };
    }

    const snapshot = await request(path, { method: "POST", body });

    if (state.liveMatchId === matchId) {
      renderLiveScoreboard(snapshot);
    }
  } catch (error) {
    toast(error.message);
    button.disabled = false;
    button.textContent = originalText;
  }
}

function connectLiveSocket(matchId) {
  if (state.liveMatchId !== matchId) return;

  const connectionLabel = $("#live-connection");
  const socketOrigin = new URL(API).origin.replace(/^http/, "ws");
  const socketURL =
    `${socketOrigin}/ws/competition-engine/matches/${encodeURIComponent(matchId)}/live/`;

  try {
    const socket = new WebSocket(socketURL);
    state.liveSocket = socket;

    socket.onopen = () => {
      if (state.liveSocket !== socket) return;

      if (connectionLabel) {
        connectionLabel.textContent = "Connected";
        connectionLabel.classList.add("connected");
      }

      if (state.livePollTimer) clearInterval(state.livePollTimer);
      state.livePollTimer = null;
    };

    socket.onmessage = event => {
      if (state.liveSocket !== socket || state.liveMatchId !== matchId) return;

      try {
        renderLiveScoreboard(JSON.parse(event.data));
      } catch (error) {
        console.error("Invalid live-score message:", error);
      }
    };

    socket.onerror = () => {
      if (connectionLabel) {
        connectionLabel.textContent = "Reconnecting...";
      }
      startLivePolling(matchId);
    };

    socket.onclose = () => {
      if (state.liveSocket !== socket || state.liveMatchId !== matchId) return;

      state.liveSocket = null;

      if (connectionLabel) {
        connectionLabel.textContent = "Reconnecting...";
        connectionLabel.classList.remove("connected");
      }

      startLivePolling(matchId);

      if (!state.liveReconnectTimer) {
        state.liveReconnectTimer = setTimeout(() => {
          state.liveReconnectTimer = null;
          if (state.liveMatchId === matchId) connectLiveSocket(matchId);
        }, 2500);
      }
    };
  } catch (error) {
    startLivePolling(matchId);
  }
}

function startLivePolling(matchId) {
  if (state.livePollTimer) return;

  const poll = async () => {
    if (state.liveMatchId !== matchId) return;

    try {
      const snapshot = await request(
        `/competition-engine/matches/${encodeURIComponent(matchId)}/live/`
      );

      if (state.liveMatchId === matchId) {
        renderLiveScoreboard(snapshot);
      }
    } catch (error) {
      console.warn("Live score refresh failed:", error.message);
    }
  };

  poll();
  state.livePollTimer = setInterval(poll, 5000);
}

// OTHER SECTIONS
async function renderCommunity(){
  const [orgs,announcements]=await Promise.all([request("/organisations/"),request("/communications/announcements/")]);
  $("#page-content").innerHTML=heading("Community","Discover the organisations and updates connected to the hub.")+
    `<div class="data-grid">${asArray(orgs).slice(0,9).map(o=>`<div class="data-card"><h3>${escapeHTML(o.name)}</h3><p>${escapeHTML(o.organisation_type)} · ${escapeHTML([o.town,o.county].filter(Boolean).join(", "))}</p>${status(o.status)}</div>`).join("")||emptyPanel("Community is growing","Registered organisations will appear here.")}</div>`+
    panel("Latest announcements",asArray(announcements).map(a=>`<div class="list-row"><div><strong>${escapeHTML(a.title)}</strong><small>${escapeHTML(a.body)}</small></div></div>`).join("")||emptyPanel("No announcements","Published announcements will appear here."));
}
async function renderReports(){
  const [c,m,o,t]=await Promise.all([request("/sport/competitions/"),request("/competition-engine/matches/"),request("/organisations/"),request("/sport/training-sessions/")]);
  $("#page-content").innerHTML=heading("Reports","A live summary of records available to your account.")+
    `<div class="stats-grid">${stat("Competitions",asArray(c).length,"Competition records")}${stat("Engine matches",asArray(m).length,"Draw and fixture records")}${stat("Organisations",asArray(o).length,"Organisation records")}${stat("Training sessions",asArray(t).length,"Session records")}</div>`+
    `<p class="muted">Advanced analytics, downloadable reports and historical performance charts require reporting endpoints that are not part of the current backend.</p>`;
}
async function renderSettings(){
  $("#page-content").innerHTML=heading("Settings","Your account and application connection.")+
    panel("Account",`<div class="list-row"><span>Email</span><strong>${escapeHTML(state.user?.email)}</strong></div><div class="list-row"><span>First name</span><strong>${escapeHTML(state.user?.first_name||"Not set")}</strong></div><div class="list-row"><span>Last name</span><strong>${escapeHTML(state.user?.last_name||"Not set")}</strong></div><div class="list-row"><span>Authentication</span><strong>Secure Django session</strong></div>`)+
    panel("Connection",`<div class="list-row"><span>API origin</span><strong>${API}</strong></div><div class="list-row"><span>Frontend origin</span><strong>${location.origin}</strong></div><div class="list-row"><span>Session storage</span><strong>Browser-managed cookie</strong></div>`);
}
async function renderMission(){
  $("#page-content").innerHTML=heading("Our Mission","One court. Many communities. A stronger badminton future.")+
    `<section class="hero"><div><p class="eyebrow">BUILT FOR THE GAME</p><h2>Connecting Kenya's badminton community.</h2><p>Badminton Hub brings players, university teams, clubs, organisers and competitions into one connected space.</p></div><div class="hero-art">🏸</div></section><div class="data-grid"><div class="data-card"><h3>Connect</h3><p>Make it easier for players and institutions to find each other and build active communities.</p></div><div class="data-card"><h3>Compete</h3><p>Organise tournaments, fixtures, draws, match results and standings in one place.</p></div><div class="data-card"><h3>Grow</h3><p>Support training, participation and the long-term development of badminton.</p></div></div>`;
}

// EVENT WIRING
$$(".auth-tab").forEach(b=>b.addEventListener("click",()=>switchAuth(b.dataset.authTab)));
$("#login-form").addEventListener("submit",async e=>{
  e.preventDefault();setAuthMessage("Signing in...");
  try{await login(e.currentTarget);}catch(err){setAuthMessage(err.message);}
});
$("#register-form").addEventListener("submit",async e=>{
  e.preventDefault();setAuthMessage("Creating account...");
  try{await register(e.currentTarget);}catch(err){setAuthMessage(err.message);}
});
$("#logout-btn").onclick=logout;
$("#main-nav").addEventListener("click",e=>{
  const b=e.target.closest("[data-page]");
  if(b)navigate(b.dataset.page);
});
$("#menu-toggle").onclick=()=>$("#sidebar").classList.toggle("sidebar-open");
$("#notification-btn").onclick=()=>navigate("messaging");
$("#global-search").addEventListener("keydown",e=>{
  if(e.key==="Enter"){
    const q=e.currentTarget.value.toLowerCase();
    const page=q.includes("team")||q.includes("university")?"teams":q.includes("player")?"players":q.includes("match")||q.includes("rank")?"rankings":q.includes("message")?"messaging":"competitions";
    navigate(page);
  }
});

async function boot(){
  try{
    await getCsrf();
    await loadMe();
    showApp();
  }catch{
    showAuth();
  }
}
boot();

})();
