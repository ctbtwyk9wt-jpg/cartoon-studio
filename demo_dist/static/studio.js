const CAMERA_TAGS = ["wide shot", "close-up", "slow push-in", "pan left", "orbit", "low angle"];

const state = {
  projects: [],
  characters: [],
  project: null,
  sceneId: null,
  view: "builder",
  selectedIngredients: new Set(),
  automations: [],
  run: null,
  busy: false,
  canWrite: true,
};

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatDetail(detail) {
  if (!detail) return "Request failed";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  return String(detail);
}

function writeHeaders(extra = {}) {
  const headers = { ...extra };
  const token = sessionStorage.getItem("studioWriteToken");
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

function requireWrite() {
  if (state.canWrite) return true;
  toast("Sign in to edit this demo.", "err");
  return false;
}

async function api(url, opts = {}) {
  const method = (opts.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD" && !requireWrite()) {
    throw new Error("Sign in to edit this demo.");
  }
  const headers = writeHeaders(opts.headers || {});
  const res = await fetch(url, { ...opts, headers });
  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    throw new Error(formatDetail(data.detail) || `Request failed (${res.status})`);
  }
  return data;
}

function toast(message, kind = "") {
  const el = $("toast");
  el.textContent = message;
  el.className = `toast show ${kind}`.trim();
  clearTimeout(toast._t);
  toast._t = setTimeout(() => {
    el.className = "toast";
  }, 3200);
}

function fileLabel(path) {
  return path ? path.split(/[\\/]/).pop() : "";
}

function activeScene() {
  if (!state.project) return null;
  return state.project.scenes.find((scene) => scene.id === state.sceneId) || state.project.scenes[0] || null;
}

function sceneDuration(scene) {
  const trim = Number(scene.trim_start || 0) + Number(scene.trim_end || 0);
  if (scene.video_path) return trim ? `clip · trim ${trim.toFixed(1)}s` : "clip ready";
  return "needs clip";
}

function setBusy(busy) {
  state.busy = busy;
  $("renderBtn").disabled = busy;
  $("runAgentBtn").disabled = busy;
  $("generateScriptBtn").disabled = busy;
  $("sideRunAgentBtn").disabled = busy;
}

async function loadHealth() {
  try {
    const [health, ready, deps] = await Promise.all([
      fetch("/health").then((r) => r.json().then((body) => ({ ok: r.ok, body }))),
      fetch("/ready").then((r) => r.json().then((body) => ({ ok: r.ok, body }))),
      api("/api/health"),
    ]);
    const healthPill = $("healthPill");
    healthPill.className = `status-pill ${health.ok && health.body.status === "ok" ? "ok" : "err"}`;
    healthPill.innerHTML = `<span class="dot"></span>/health ${health.body.status || "down"}`;

    const readyPill = $("readyPill");
    const readyOk = ready.ok && ready.body.status === "ready";
    readyPill.className = `status-pill ${readyOk ? "ok" : "err"}`;
    readyPill.innerHTML = `<span class="dot"></span>/ready ${ready.body.status || "down"}`;
    readyPill.title = `FFmpeg ${deps.ffmpeg ? "ready" : "missing"} · LLM ${deps.ollama_running ? "online" : "offline"}`;
  } catch (err) {
    $("healthPill").className = "status-pill err";
    $("readyPill").className = "status-pill err";
    toast(err.message, "err");
  }
}

async function loadCharacters() {
  state.characters = await api("/api/characters");
  renderIngredients();
  renderCast();
}

async function loadProjects(selectId = null) {
  state.projects = await api("/api/projects");
  if (!state.projects.length) {
    const created = await api("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "Untitled episode", format: "landscape" }),
    });
    state.projects = [created];
  }
  const select = $("projectSelect");
  select.innerHTML = state.projects
    .map((project) => `<option value="${escapeHtml(project.id)}">${escapeHtml(project.title)}</option>`)
    .join("");
  const target = selectId || state.project?.id || state.projects[0].id;
  select.value = state.projects.some((project) => project.id === target) ? target : state.projects[0].id;
  await openProject(select.value);
}

async function openProject(projectId) {
  state.project = await api(`/api/projects/${projectId}`);
  if (!state.project.scenes.some((scene) => scene.id === state.sceneId)) {
    state.sceneId = state.project.scenes[0]?.id || null;
  }
  $("ideaInput").value = state.project.idea || "";
  $("agentGoal").value = state.project.idea || "";
  $("formatSelect").value = state.project.format || "landscape";
  $("transitionSelect").value = state.project.transition_type || "fade";
  $("colorPresetSelect").value = state.project.color_preset || "none";
  $("subsCheck").checked = Boolean(state.project.subtitles_enabled);
  $("duckingCheck").checked = Boolean(state.project.music_ducking);
  const assets = [
    state.project.music_path && `Music: ${fileLabel(state.project.music_path)}`,
    state.project.logo_path && `Logo: ${fileLabel(state.project.logo_path)}`,
    state.project.intro_path && `Intro: ${fileLabel(state.project.intro_path)}`,
    state.project.outro_path && `Outro: ${fileLabel(state.project.outro_path)}`,
  ].filter(Boolean);
  $("assetStatus").textContent = assets.length ? assets.join(" · ") : "No project assets uploaded yet.";
  if (state.project.output_path) {
    $("downloadLink").classList.remove("hidden");
    $("downloadLink").href = `/api/projects/${state.project.id}/output`;
  } else {
    $("downloadLink").classList.add("hidden");
  }
  fillComposer();
  renderAll();
}

function fillComposer() {
  const scene = activeScene();
  $("promptInput").value = scene?.image_prompt || "";
  $("dialogueInput").value = scene?.dialogue || "";
}

function renderAll() {
  renderCinema();
  renderTimeline();
  renderStoryboard();
  renderIngredients();
}

function renderCinema() {
  const scene = activeScene();
  const video = $("cinemaVideo");
  const card = $("sceneCard");
  if (state.project?.output_path && !scene?.video_path) {
    card.classList.add("hidden");
    video.classList.remove("hidden");
    video.src = `/api/projects/${state.project.id}/output?t=${Date.now()}`;
    return;
  }
  if (scene?.video_path) {
    card.classList.add("hidden");
    video.classList.remove("hidden");
    video.src = `/api/scenes/${scene.id}/media/video?t=${Date.now()}`;
    return;
  }
  video.pause();
  video.removeAttribute("src");
  video.classList.add("hidden");
  card.classList.remove("hidden");
  if (!scene) {
    card.innerHTML = `
      <div class="scene-kicker">SceneBuilder</div>
      <h2>Start a scene</h2>
      <p>Create a project, write a prompt, attach Ingredients, then upload clips or run the AI crew.</p>`;
    return;
  }
  const ingredients = scene.character_name
    ? `<span class="meta-chip">${escapeHtml(scene.character_name)}</span>`
    : "";
  card.innerHTML = `
    <div class="scene-kicker">Scene ${scene.position}</div>
    <h2>${escapeHtml(scene.character_name || "Untitled shot")}</h2>
    <p>${escapeHtml(scene.image_prompt || "No visual prompt yet. Write one in the composer below.")}</p>
    <div class="scene-meta-row">
      ${ingredients}
      <span class="meta-chip">${escapeHtml(scene.motion_prompt || "camera unset")}</span>
      <span class="meta-chip">${scene.dialogue ? "dialogue" : "no dialogue"}</span>
      <span class="meta-chip">${scene.video_path ? "clip attached" : "awaiting clip"}</span>
    </div>`;
}

function renderTimeline() {
  const strip = $("filmstrip");
  const scenes = state.project?.scenes || [];
  $("timelineMeta").textContent = scenes.length ? `${scenes.length} scenes` : "No scenes yet";
  if (!scenes.length) {
    strip.innerHTML = `<div class="empty">Add a scene or generate a storyboard to fill the timeline.</div>`;
    return;
  }
  strip.innerHTML = scenes
    .map((scene, index) => `
      <article class="clip ${scene.id === state.sceneId ? "active" : ""}" data-scene="${escapeHtml(scene.id)}" draggable="true">
        <div class="clip-top"><span>0${index + 1}</span><span>${escapeHtml(sceneDuration(scene))}</span></div>
        <strong>${escapeHtml(scene.character_name || `Scene ${index + 1}`)}</strong>
        <p>${escapeHtml(scene.image_prompt || scene.dialogue || "Empty scene")}</p>
        <div class="clip-status ${scene.video_path ? "ready" : ""}">${scene.video_path ? "Media ready" : "No media"}</div>
        <div class="clip-actions">
          <button type="button" data-move="-1">←</button>
          <button type="button" data-move="1">→</button>
          <button type="button" data-delete="1">Delete</button>
        </div>
      </article>`)
    .join("");
}

function renderStoryboard() {
  const grid = $("storyboardGrid");
  const scenes = state.project?.scenes || [];
  if (!scenes.length) {
    grid.innerHTML = `<div class="empty">Storyboard is empty. Generate scenes from an idea or add them in SceneBuilder.</div>`;
    return;
  }
  grid.innerHTML = scenes
    .map((scene, index) => `
      <article class="board-card ${scene.id === state.sceneId ? "active" : ""}" data-scene="${escapeHtml(scene.id)}">
        <div class="thumb">
          ${scene.video_path
            ? `<video src="/api/scenes/${scene.id}/media/video" muted></video>`
            : `Scene ${index + 1}`}
        </div>
        <div class="body">
          <strong>${escapeHtml(scene.character_name || `Scene ${index + 1}`)}</strong>
          <div class="muted">${escapeHtml(scene.image_prompt || "No prompt")}</div>
          <div class="muted">${escapeHtml(scene.dialogue || "No dialogue")}</div>
        </div>
      </article>`)
    .join("");
}

function renderIngredients() {
  const chips = state.characters
    .map((character) => {
      const active = state.selectedIngredients.has(character.id) ? "active" : "";
      return `<button type="button" class="chip ${active}" data-ingredient="${escapeHtml(character.id)}">${escapeHtml(character.name)}</button>`;
    })
    .join("");
  $("ingredientChips").innerHTML = chips || `<span class="muted">No Ingredients yet</span>`;
  $("sideIngredients").innerHTML = chips || `<span class="muted">Create characters in Cast &amp; Assets.</span>`;
  $("cameraChips").innerHTML = CAMERA_TAGS.map(
    (tag) => `<button type="button" class="chip" data-camera="${escapeHtml(tag)}">${escapeHtml(tag)}</button>`
  ).join("");
  $("sideCastCards").innerHTML = state.characters
    .map(
      (character) => `
      <div class="char-card">
        <header><strong>${escapeHtml(character.name)}</strong></header>
        <div class="muted">${escapeHtml(character.visual_prompt)}</div>
      </div>`
    )
    .join("");
}

function renderCast() {
  const list = $("castList");
  if (!state.characters.length) {
    list.innerHTML = `<div class="empty">No characters yet. Save an Ingredient to reuse it across scenes.</div>`;
    return;
  }
  list.innerHTML = state.characters
    .map(
      (character) => `
      <div class="char-card">
        <header>
          <strong>${escapeHtml(character.name)}</strong>
          <div class="toolbar">
            <button class="ghost" type="button" data-edit-char="${escapeHtml(character.id)}">Edit</button>
            <button class="danger" type="button" data-delete-char="${escapeHtml(character.id)}">Delete</button>
          </div>
        </header>
        <div class="muted">${escapeHtml(character.visual_prompt)}</div>
        ${character.style_tag ? `<div class="muted">Style: ${escapeHtml(character.style_tag)}</div>` : ""}
        ${character.voice_note ? `<div class="muted">Voice: ${escapeHtml(character.voice_note)}</div>` : ""}
      </div>`
    )
    .join("");
}

function selectedCharacterNames() {
  return state.characters.filter((character) => state.selectedIngredients.has(character.id)).map((character) => character.name);
}

async function saveActiveScene() {
  const scene = activeScene();
  if (!scene) {
    await addScene();
    return;
  }
  const names = selectedCharacterNames();
  await api(`/api/scenes/${scene.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      image_prompt: $("promptInput").value.trim(),
      dialogue: $("dialogueInput").value.trim(),
      character_name: names[0] || scene.character_name || "",
      motion_prompt: scene.motion_prompt || "",
    }),
  });
  await openProject(state.project.id);
  toast("Scene saved", "ok");
}

async function addScene() {
  if (!state.project) return;
  const names = selectedCharacterNames();
  const created = await api(`/api/projects/${state.project.id}/scenes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      character_name: names[0] || "",
      image_prompt: $("promptInput").value.trim(),
      dialogue: $("dialogueInput").value.trim(),
    }),
  });
  state.sceneId = created.id;
  await openProject(state.project.id);
}

async function moveScene(sceneId, direction) {
  const ids = state.project.scenes.map((scene) => scene.id);
  const index = ids.indexOf(sceneId);
  const target = index + direction;
  if (index < 0 || target < 0 || target >= ids.length) return;
  [ids[index], ids[target]] = [ids[target], ids[index]];
  state.project = await api(`/api/projects/${state.project.id}/reorder`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scene_ids: ids }),
  });
  renderAll();
}

async function uploadSceneFile(kind, file) {
  const scene = activeScene();
  if (!scene || !file) return;
  const form = new FormData();
  form.append("file", file);
  await api(`/api/scenes/${scene.id}/upload-${kind}`, { method: "POST", body: form });
  await openProject(state.project.id);
  toast(`${kind} uploaded`, "ok");
}

async function saveProjectSettings() {
  if (!state.project) return;
  await api(`/api/projects/${state.project.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      idea: $("ideaInput").value.trim(),
      format: $("formatSelect").value,
      transition_type: $("transitionSelect").value,
      color_preset: $("colorPresetSelect").value,
      subtitles_enabled: $("subsCheck").checked,
      music_ducking: $("duckingCheck").checked,
    }),
  });
}

async function generateStoryboard() {
  const idea = ($("ideaInput").value || $("promptInput").value || $("agentGoal").value).trim();
  if (idea.length < 3) {
    toast("Add an episode idea before generating a storyboard.", "err");
    return;
  }
  setBusy(true);
  try {
    await saveProjectSettings();
    state.project = await api(`/api/projects/${state.project.id}/generate-script`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        idea,
        character_ids: [...state.selectedIngredients],
        num_scenes: Number($("numScenesInput").value) || 6,
      }),
    });
    state.sceneId = state.project.scenes[0]?.id || null;
    await loadProjects(state.project.id);
    toast("Storyboard generated", "ok");
  } catch (err) {
    toast(err.message, "err");
  } finally {
    setBusy(false);
  }
}

async function runAgent() {
  if (!state.project) return;
  setBusy(true);
  $("agentStatus").textContent = "Running AI crew…";
  try {
    const preset = state.automations.find((item) => item.id === $("agentPreset").value);
    const run = await api(`/api/agents/projects/${state.project.id}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        goal: $("agentGoal").value.trim() || $("ideaInput").value.trim(),
        num_scenes: preset?.num_scenes || 4,
        character_ids: [...state.selectedIngredients],
        selected_agents: preset?.selected_agents,
        pause_at_checkpoints: Boolean(preset?.pause_at_checkpoints),
        apply_to_project: true,
      }),
    });
    state.run = run;
    renderRun(run);
    if (run.status === "completed") {
      await openProject(state.project.id);
      toast("Agent pipeline completed", "ok");
    }
  } catch (err) {
    $("agentStatus").textContent = err.message;
    toast(err.message, "err");
  } finally {
    setBusy(false);
  }
}

function renderRun(run) {
  $("agentStatus").textContent = `${run.status}${run.current_stage ? " · " + run.current_stage : ""}`;
  $("agentLogs").innerHTML = (run.logs || [])
    .slice(-8)
    .map((log) => `<div class="run-log"><strong>${escapeHtml(log.agent_name)}</strong> ${escapeHtml(log.message)}</div>`)
    .join("");
  $("checkpointBar").classList.toggle("hidden", run.status !== "awaiting_approval");
}

async function handleCheckpoint(approved) {
  if (!state.run) return;
  const feedback = approved ? "" : prompt("Revision notes for the crew:", "Make the story funnier") || "";
  setBusy(true);
  try {
    const run = await api(`/api/agents/runs/${state.run.run_id}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ approved, feedback }),
    });
    state.run = run;
    renderRun(run);
    if (run.status === "completed") await openProject(state.project.id);
  } catch (err) {
    toast(err.message, "err");
  } finally {
    setBusy(false);
  }
}

async function renderEpisode() {
  if (!state.project) return;
  setBusy(true);
  $("renderStatus").textContent = "Rendering episode…";
  try {
    await saveProjectSettings();
    const result = await api(`/api/projects/${state.project.id}/render`, { method: "POST" });
    const url = `${result.download_url}?t=${Date.now()}`;
    $("cinemaVideo").classList.remove("hidden");
    $("sceneCard").classList.add("hidden");
    $("cinemaVideo").src = url;
    $("downloadLink").classList.remove("hidden");
    $("downloadLink").href = url;
    $("renderStatus").textContent = `Ready · ${Number(result.duration).toFixed(1)}s · ${result.scenes_count} scenes`;
    toast("Render complete", "ok");
    await openProject(state.project.id);
  } catch (err) {
    $("renderStatus").textContent = err.message;
    toast(err.message, "err");
  } finally {
    setBusy(false);
  }
}

function switchView(view) {
  state.view = view;
  document.querySelectorAll(".views button").forEach((btn) => btn.classList.toggle("active", btn.dataset.view === view));
  document.querySelectorAll(".view").forEach((panel) => panel.classList.toggle("active", panel.id === `view-${view}`));
}

function switchSide(name) {
  document.querySelectorAll(".side-tabs button").forEach((btn) => btn.classList.toggle("active", btn.dataset.side === name));
  document.querySelectorAll(".side-section").forEach((panel) => panel.classList.toggle("active", panel.id === `side-${name}`));
}

function bindUploads() {
  $("clipUpload").addEventListener("change", (event) => uploadSceneFile("video", event.target.files[0]).catch((err) => toast(err.message, "err")));
  $("voiceUpload").addEventListener("change", (event) => uploadSceneFile("audio", event.target.files[0]).catch((err) => toast(err.message, "err")));
  [
    ["musicUpload", "music"],
    ["logoUpload", "logo"],
    ["introUpload", "intro"],
    ["outroUpload", "outro"],
  ].forEach(([id, asset]) => {
    $(id).addEventListener("change", async (event) => {
      const file = event.target.files[0];
      if (!file) return;
      const form = new FormData();
      form.append("file", file);
      try {
        await api(`/api/projects/${state.project.id}/upload-asset/${asset}`, { method: "POST", body: form });
        await openProject(state.project.id);
        toast(`${asset} uploaded`, "ok");
      } catch (err) {
        toast(err.message, "err");
      }
    });
  });
}

function bindEvents() {
  document.querySelectorAll(".views button").forEach((btn) => btn.addEventListener("click", () => switchView(btn.dataset.view)));
  document.querySelectorAll(".side-tabs button").forEach((btn) => btn.addEventListener("click", () => switchSide(btn.dataset.side)));
  $("togglePanelBtn").addEventListener("click", () => $("workspace").classList.toggle("panel-collapsed"));
  $("projectSelect").addEventListener("change", (event) => openProject(event.target.value).catch((err) => toast(err.message, "err")));
  $("newProjectBtn").addEventListener("click", () => $("projectModal").classList.add("show"));
  $("cancelProjectBtn").addEventListener("click", () => $("projectModal").classList.remove("show"));
  $("projectForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const created = await api("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: $("newTitle").value.trim() || "Untitled episode",
          idea: $("newIdea").value.trim(),
          format: $("newFormat").value,
        }),
      });
      $("projectModal").classList.remove("show");
      await loadProjects(created.id);
    } catch (err) {
      toast(err.message, "err");
    }
  });

  $("saveSceneBtn").addEventListener("click", () => saveActiveScene().catch((err) => toast(err.message, "err")));
  $("addSceneBtn").addEventListener("click", () => addScene().catch((err) => toast(err.message, "err")));
  $("storyboardAddBtn").addEventListener("click", () => addScene().catch((err) => toast(err.message, "err")));
  $("generateScriptBtn").addEventListener("click", generateStoryboard);
  $("runAgentBtn").addEventListener("click", runAgent);
  $("sideRunAgentBtn").addEventListener("click", runAgent);
  $("approveBtn").addEventListener("click", () => handleCheckpoint(true));
  $("reviseBtn").addEventListener("click", () => handleCheckpoint(false));
  $("renderBtn").addEventListener("click", renderEpisode);

  $("filmstrip").addEventListener("click", async (event) => {
    const clip = event.target.closest(".clip");
    if (!clip) return;
    const sceneId = clip.dataset.scene;
    if (event.target.dataset.delete) {
      try {
        await api(`/api/scenes/${sceneId}`, { method: "DELETE" });
        if (state.sceneId === sceneId) state.sceneId = null;
        await openProject(state.project.id);
      } catch (err) {
        toast(err.message, "err");
      }
      return;
    }
    if (event.target.dataset.move) {
      try {
        await moveScene(sceneId, Number(event.target.dataset.move));
      } catch (err) {
        toast(err.message, "err");
      }
      return;
    }
    state.sceneId = sceneId;
    fillComposer();
    renderAll();
  });

  $("storyboardGrid").addEventListener("click", (event) => {
    const card = event.target.closest(".board-card");
    if (!card) return;
    state.sceneId = card.dataset.scene;
    switchView("builder");
    fillComposer();
    renderAll();
  });

  document.body.addEventListener("click", (event) => {
    const ingredient = event.target.closest("[data-ingredient]");
    if (ingredient) {
      const id = ingredient.dataset.ingredient;
      if (state.selectedIngredients.has(id)) state.selectedIngredients.delete(id);
      else state.selectedIngredients.add(id);
      renderIngredients();
    }
    const camera = event.target.closest("[data-camera]");
    if (camera) {
      const scene = activeScene();
      const tag = camera.dataset.camera;
      $("promptInput").value = `${$("promptInput").value} ${tag}`.trim();
      if (scene) scene.motion_prompt = tag;
    }
  });

  $("characterForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = {
      name: $("charName").value.trim(),
      visual_prompt: $("charVisual").value.trim(),
      style_tag: $("charStyle").value.trim(),
      voice_note: $("charVoice").value.trim(),
    };
    if (!payload.name || !payload.visual_prompt) {
      toast("Name and appearance are required.", "err");
      return;
    }
    try {
      const editId = $("charEditId").value;
      if (editId) {
        await api(`/api/characters/${editId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
      } else {
        await api("/api/characters", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
      }
      $("characterForm").reset();
      $("charEditId").value = "";
      await loadCharacters();
      toast("Character saved", "ok");
    } catch (err) {
      toast(err.message, "err");
    }
  });

  $("resetCharBtn").addEventListener("click", () => {
    $("characterForm").reset();
    $("charEditId").value = "";
  });

  $("castList").addEventListener("click", async (event) => {
    const editId = event.target.dataset.editChar;
    const deleteId = event.target.dataset.deleteChar;
    if (editId) {
      const character = state.characters.find((item) => item.id === editId);
      if (!character) return;
      $("charEditId").value = character.id;
      $("charName").value = character.name;
      $("charVisual").value = character.visual_prompt;
      $("charStyle").value = character.style_tag || "";
      $("charVoice").value = character.voice_note || "";
      switchView("cast");
    }
    if (deleteId) {
      try {
        await api(`/api/characters/${deleteId}`, { method: "DELETE" });
        state.selectedIngredients.delete(deleteId);
        await loadCharacters();
      } catch (err) {
        toast(err.message, "err");
      }
    }
  });

  ["formatSelect", "transitionSelect", "colorPresetSelect", "subsCheck", "duckingCheck", "ideaInput"].forEach((id) => {
    $(id).addEventListener("change", () => saveProjectSettings().catch((err) => toast(err.message, "err")));
  });
}

async function loadAutomations() {
  state.automations = await api("/api/agents/automations");
  $("agentPreset").innerHTML = state.automations
    .map((preset) => `<option value="${escapeHtml(preset.id)}">${escapeHtml(preset.title)}</option>`)
    .join("");
}

async function loadAuthStatus() {
  const status = await api("/api/auth/status");
  state.canWrite = Boolean(status.can_write);
  document.body.classList.toggle("demo-mode", !state.canWrite);
  const pill = $("demoPill");
  if (pill) {
    pill.classList.toggle("demo", !state.canWrite);
    pill.classList.toggle("hidden", state.canWrite);
    pill.innerHTML = `<span class="dot"></span>Interactive web demo`;
    pill.classList.remove("hidden");
    pill.classList.add("demo");
  }
}

async function init() {
  bindEvents();
  bindUploads();
  try {
    await loadAuthStatus();
    await loadHealth();
    await loadCharacters();
    await loadAutomations();
    await loadProjects();
  } catch (err) {
    toast(err.message, "err");
  }
}

init();
