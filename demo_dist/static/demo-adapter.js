(() => {
  const STORE_KEY = "cartoonStudioStaticDemo";

  const seed = () => ({
    characters: [
      {
        id: "char-mira",
        name: "Mira",
        visual_prompt: "small orange fox wearing a teal scarf, bright curious eyes, cinematic 3D cartoon",
        style_tag: "cinematic 3d",
        voice_note: "warm, curious, youthful",
        created_at: "2026-12-27T00:00:00+00:00",
      },
      {
        id: "char-pip",
        name: "Pip",
        visual_prompt: "tiny lantern sprite made of amber glass and firefly light, floating beside Mira",
        style_tag: "cinematic 3d",
        voice_note: "soft, chiming, playful",
        created_at: "2026-12-27T00:00:01+00:00",
      },
      {
        id: "char-owl",
        name: "Baker Owl",
        visual_prompt: "round snowy owl baker in a flour-dusted apron, gold spectacles, gentle smile",
        style_tag: "cinematic 3d",
        voice_note: "kind, low, storyteller",
        created_at: "2026-12-27T00:00:02+00:00",
      },
    ],
    projects: [
      {
        id: "proj-bakery",
        title: "Midnight Bakery",
        idea: "A fox follows lantern light to a floating bakery that only appears after midnight.",
        format: "landscape",
        music_path: null,
        music_volume: 0.18,
        music_ducking: 1,
        subtitles_enabled: 1,
        subtitle_mode: "auto",
        keep_video_length: 0,
        transition_type: "fade",
        transition_duration: 0.4,
        color_preset: "cinematic",
        lut_path: null,
        logo_path: null,
        logo_position: "top_right",
        logo_opacity: 0.85,
        intro_path: null,
        outro_path: null,
        output_path: null,
        created_at: "2026-12-27T00:00:00+00:00",
        updated_at: "2026-12-27T00:00:00+00:00",
        scenes: [
          scene("scene-1", "proj-bakery", 1, "Mira", "Wide shot of Mira the fox on a moonlit rooftop, teal scarf moving in the wind, distant floating bakery lanterns, cinematic 3D", "slow push-in", "The bakery only appears after midnight."),
          scene("scene-2", "proj-bakery", 2, "Pip", "Close-up of Pip the lantern sprite lighting a brass key above the city tiles, warm rim light, cinematic 3D", "orbit", "Follow the light, and do not look down."),
          scene("scene-3", "proj-bakery", 3, "Mira", "Mira catching a floating pastry outside the bakery window, powdered sugar sparkle, cinematic 3D", "slow push-in", "I knew the map was real."),
          scene("scene-4", "proj-bakery", 4, "Baker Owl", "Baker Owl offering Mira a warm loaf inside the floating bakery, lantern glow, cinematic 3D", "wide shot", "Every midnight recipe needs a brave guest."),
        ],
      },
    ],
    runs: {},
  });

  function scene(id, projectId, position, character, prompt, motion, dialogue) {
    return {
      id,
      project_id: projectId,
      position,
      character_name: character,
      image_prompt: prompt,
      motion_prompt: motion,
      dialogue,
      video_path: null,
      audio_path: null,
      sfx_path: null,
      sfx_volume: 0.65,
      trim_start: 0,
      trim_end: 0,
    };
  }

  function load() {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (raw) return JSON.parse(raw);
    } catch {
      /* keep seed */
    }
    return seed();
  }

  function save(db) {
    localStorage.setItem(STORE_KEY, JSON.stringify(db));
  }

  function uid(prefix) {
    return `${prefix}-${Math.random().toString(16).slice(2, 10)}`;
  }

  function json(data, status = 200) {
    return new Response(JSON.stringify(data), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  }

  function projectSummary(project) {
    return { ...project, scene_count: project.scenes.length, scenes: undefined };
  }

  function findProject(db, id) {
    return db.projects.find((project) => project.id === id);
  }

  function findScene(db, id) {
    for (const project of db.projects) {
      const found = project.scenes.find((item) => item.id === id);
      if (found) return { project, scene: found };
    }
    return null;
  }

  async function readBody(input, init) {
    const body = init?.body;
    if (!body) return {};
    if (typeof body === "string") {
      try {
        return JSON.parse(body);
      } catch {
        return {};
      }
    }
    return {};
  }

  async function handle(url, init = {}) {
    const parsed = new URL(url, window.location.origin);
    const path = parsed.pathname;
    const method = (init.method || "GET").toUpperCase();
    const db = load();

    if (path === "/health") return json({ status: "ok" });
    if (path === "/ready") return json({ status: "ready", database: true });
    if (path === "/api/health") {
      return json({
        ffmpeg: true,
        ollama_running: true,
        ollama_model_ready: true,
        ollama_model: "demo",
        whisper_available: false,
        database: true,
      });
    }
    if (path === "/api/auth/status") {
      return json({ authenticated: true, demo_mode: true, can_write: true });
    }
    if (path === "/api/agents/automations") {
      return json([
        {
          id: "shorts_express",
          title: "Shorts Express (1-Click)",
          subtitle: "Fast demo episode with story, visuals, and timeline notes.",
          num_scenes: 4,
          pause_at_checkpoints: false,
          selected_agents: ["story_architect", "storyboard_lead"],
        },
      ]);
    }
    if (path === "/api/characters" && method === "GET") return json(db.characters);
    if (path === "/api/characters" && method === "POST") {
      const body = await readBody(null, init);
      const created = {
        id: uid("char"),
        name: body.name || "New character",
        visual_prompt: body.visual_prompt || "",
        style_tag: body.style_tag || "",
        voice_note: body.voice_note || "",
        created_at: new Date().toISOString(),
      };
      db.characters.unshift(created);
      save(db);
      return json(created);
    }
    const characterMatch = path.match(/^\/api\/characters\/([^/]+)$/);
    if (characterMatch && method === "PATCH") {
      const body = await readBody(null, init);
      const character = db.characters.find((item) => item.id === characterMatch[1]);
      if (!character) return json({ detail: "Character not found" }, 404);
      Object.assign(character, body);
      save(db);
      return json(character);
    }
    if (characterMatch && method === "DELETE") {
      db.characters = db.characters.filter((item) => item.id !== characterMatch[1]);
      save(db);
      return json({ deleted: true });
    }
    if (path === "/api/projects" && method === "GET") {
      return json(db.projects.map(projectSummary));
    }
    if (path === "/api/projects" && method === "POST") {
      const body = await readBody(null, init);
      const created = {
        ...seed().projects[0],
        id: uid("proj"),
        title: body.title || "Untitled episode",
        idea: body.idea || "",
        format: body.format || "landscape",
        output_path: null,
        scenes: [],
      };
      db.projects.unshift(created);
      save(db);
      return json({ ...created, scene_count: 0 });
    }
    const projectMatch = path.match(/^\/api\/projects\/([^/]+)$/);
    if (projectMatch && method === "GET") {
      const project = findProject(db, projectMatch[1]);
      return project ? json(project) : json({ detail: "Project not found" }, 404);
    }
    if (projectMatch && method === "PATCH") {
      const project = findProject(db, projectMatch[1]);
      if (!project) return json({ detail: "Project not found" }, 404);
      Object.assign(project, await readBody(null, init));
      save(db);
      return json(project);
    }
    if (projectMatch && method === "DELETE") {
      db.projects = db.projects.filter((project) => project.id !== projectMatch[1]);
      save(db);
      return json({ deleted: true });
    }
    const scenesMatch = path.match(/^\/api\/projects\/([^/]+)\/scenes$/);
    if (scenesMatch && method === "POST") {
      const project = findProject(db, scenesMatch[1]);
      if (!project) return json({ detail: "Project not found" }, 404);
      const body = await readBody(null, init);
      const created = scene(uid("scene"), project.id, project.scenes.length + 1, body.character_name || "", body.image_prompt || "", body.motion_prompt || "", body.dialogue || "");
      project.scenes.push(created);
      save(db);
      return json(created);
    }
    const reorderMatch = path.match(/^\/api\/projects\/([^/]+)\/reorder$/);
    if (reorderMatch && method === "POST") {
      const project = findProject(db, reorderMatch[1]);
      if (!project) return json({ detail: "Project not found" }, 404);
      const body = await readBody(null, init);
      const order = body.scene_ids || [];
      project.scenes = order.map((id, index) => {
        const found = project.scenes.find((item) => item.id === id);
        return { ...found, position: index + 1 };
      });
      save(db);
      return json(project);
    }
    const generateMatch = path.match(/^\/api\/projects\/([^/]+)\/generate-script$/);
    if (generateMatch && method === "POST") {
      const project = findProject(db, generateMatch[1]);
      if (!project) return json({ detail: "Project not found" }, 404);
      const body = await readBody(null, init);
      project.idea = body.idea || project.idea;
      project.title = project.title || "Midnight Bakery";
      if (!project.scenes.length) project.scenes = seed().projects[0].scenes.map((item, index) => ({ ...item, id: uid("scene"), project_id: project.id, position: index + 1 }));
      save(db);
      return json(project);
    }
    const renderMatch = path.match(/^\/api\/projects\/([^/]+)\/render$/);
    if (renderMatch && method === "POST") {
      const project = findProject(db, renderMatch[1]);
      if (!project) return json({ detail: "Project not found" }, 404);
      project.output_path = "demo://final_episode.mp4";
      save(db);
      return json({
        duration: project.scenes.length * 4,
        scenes_count: project.scenes.length,
        subtitle_source: "dialogue",
        transition: project.transition_type || "fade",
        ducking: true,
        download_url: `/api/projects/${project.id}/output`,
      });
    }
    const outputMatch = path.match(/^\/api\/projects\/([^/]+)\/output$/);
    if (outputMatch && method === "GET") {
      return new Response("demo", { status: 200, headers: { "Content-Type": "video/mp4" } });
    }
    const assetMatch = path.match(/^\/api\/projects\/([^/]+)\/upload-asset\/([^/]+)$/);
    if (assetMatch && method === "POST") {
      const project = findProject(db, assetMatch[1]);
      if (!project) return json({ detail: "Project not found" }, 404);
      const key = { music: "music_path", logo: "logo_path", intro: "intro_path", outro: "outro_path", lut: "lut_path" }[assetMatch[2]];
      if (key) project[key] = `demo://${assetMatch[2]}`;
      save(db);
      return json(project);
    }
    const sceneMatch = path.match(/^\/api\/scenes\/([^/]+)$/);
    if (sceneMatch && method === "PATCH") {
      const found = findScene(db, sceneMatch[1]);
      if (!found) return json({ detail: "Scene not found" }, 404);
      Object.assign(found.scene, await readBody(null, init));
      save(db);
      return json(found.scene);
    }
    if (sceneMatch && method === "DELETE") {
      const found = findScene(db, sceneMatch[1]);
      if (!found) return json({ detail: "Scene not found" }, 404);
      found.project.scenes = found.project.scenes.filter((item) => item.id !== sceneMatch[1]).map((item, index) => ({ ...item, position: index + 1 }));
      save(db);
      return json({ deleted: true });
    }
    const uploadMatch = path.match(/^\/api\/scenes\/([^/]+)\/upload-(video|audio|sfx)$/);
    if (uploadMatch && method === "POST") {
      const found = findScene(db, uploadMatch[1]);
      if (!found) return json({ detail: "Scene not found" }, 404);
      found.scene[`${uploadMatch[2]}_path`] = `demo://${uploadMatch[2]}`;
      save(db);
      return json(found.scene);
    }
    const runMatch = path.match(/^\/api\/agents\/projects\/([^/]+)\/run$/);
    if (runMatch && method === "POST") {
      const run = {
        run_id: uid("run"),
        project_id: runMatch[1],
        status: "completed",
        current_stage: null,
        logs: [
          { agent_name: "Story Architect", stage: "story_architect", message: "Drafted the Midnight Bakery beats.", timestamp: new Date().toISOString() },
          { agent_name: "Storyboard Lead", stage: "storyboard_lead", message: "Laid out four cinematic shots.", timestamp: new Date().toISOString() },
        ],
      };
      db.runs[run.run_id] = run;
      save(db);
      return json(run);
    }
    const approveMatch = path.match(/^\/api\/agents\/runs\/([^/]+)\/approve$/);
    if (approveMatch && method === "POST") {
      const run = db.runs[approveMatch[1]] || { run_id: approveMatch[1], status: "completed", logs: [] };
      run.status = "completed";
      save(db);
      return json(run);
    }
    return json({ detail: `No demo route for ${method} ${path}` }, 404);
  }

  const originalFetch = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = typeof input === "string" ? input : input.url;
    const path = new URL(url, window.location.origin).pathname;
    if (path === "/health" || path === "/ready" || path.startsWith("/api/")) {
      return handle(url, init || (typeof input === "string" ? {} : input));
    }
    return originalFetch(input, init);
  };
})();
