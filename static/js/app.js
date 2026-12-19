let originalPreviewUrl = null;
let editedPreviewUrl = null;
let showingOriginal = false;

// Switch between Photo Cleansing Agent and Auto-Collage Studio
document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".mode-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const target = btn.dataset.mode;
    document.getElementById("panelEditor").classList.toggle("hidden", target !== "editor");
    document.getElementById("panelCollage").classList.toggle("hidden", target !== "collage");
  });
});

// Prompt preset chips
document.querySelectorAll(".preset-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.getElementById("editPrompt").value = chip.dataset.prompt;
  });
});

// Single Photo Dropzone
const singleInput = document.getElementById("singleImageInput");
document.getElementById("singleDropzone").addEventListener("click", () => singleInput.click());
singleInput.addEventListener("change", () => {
  if (singleInput.files.length > 0) {
    const file = singleInput.files[0];
    document.getElementById("singleFileLabel").textContent = "Loaded: " + file.name;
    originalPreviewUrl = URL.createObjectURL(file);
    document.getElementById("emptyPreview").classList.add("hidden");
    document.getElementById("previewContainer").classList.remove("hidden");
    document.getElementById("stageImage").src = originalPreviewUrl;
    document.getElementById("viewBadge").textContent = "ORIGINAL INPUT";
  }
});

// Collage Multi-Photo Dropzone
const collageInput = document.getElementById("collageImagesInput");
document.getElementById("collageDropzone").addEventListener("click", () => collageInput.click());
collageInput.addEventListener("change", () => {
  if (collageInput.files.length > 0) {
    document.getElementById("collageFileLabel").textContent =
      `${collageInput.files.length} photo(s) selected for Auto-Collage`;
  }
});

// Hold-to-compare Original vs Edited
const compareBtn = document.getElementById("holdCompareBtn");
compareBtn.addEventListener("mousedown", () => {
  if (originalPreviewUrl && editedPreviewUrl) {
    document.getElementById("stageImage").src = originalPreviewUrl;
    document.getElementById("viewBadge").textContent = "BEFORE (ORIGINAL)";
  }
});
compareBtn.addEventListener("mouseup", () => {
  if (editedPreviewUrl) {
    document.getElementById("stageImage").src = editedPreviewUrl;
    document.getElementById("viewBadge").textContent = "AFTER (AI EDITED)";
  }
});
compareBtn.addEventListener("touchstart", () => {
  if (originalPreviewUrl && editedPreviewUrl) {
    document.getElementById("stageImage").src = originalPreviewUrl;
    document.getElementById("viewBadge").textContent = "BEFORE (ORIGINAL)";
  }
});
compareBtn.addEventListener("touchend", () => {
  if (editedPreviewUrl) {
    document.getElementById("stageImage").src = editedPreviewUrl;
    document.getElementById("viewBadge").textContent = "AFTER (AI EDITED)";
  }
});

// Run Autonomous Photo Editor
document.getElementById("editorForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!singleInput.files.length) {
    alert("Please upload a photo first.");
    return;
  }
  const btn = document.getElementById("runEditBtn");
  btn.disabled = true;
  btn.textContent = "Agent Processing Image...";

  const fd = new FormData();
  fd.append("image", singleInput.files[0]);
  fd.append("prompt", document.getElementById("editPrompt").value);
  fd.append("auto_cleanse", document.getElementById("optCleanse").value);
  fd.append("auto_tone_hdr", document.getElementById("optTone").value);
  fd.append("remove_backdrop", document.getElementById("optBackdrop").value);
  fd.append("backdrop_mode", document.getElementById("optBackdropMode").value);
  fd.append("color_grade", document.getElementById("optGrade").value);
  fd.append("resize_preset", document.getElementById("optResize").value);
  fd.append("api_key", document.getElementById("apiKey").value);

  try {
    const res = await fetch("/api/agent/edit", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Edit failed");

    editedPreviewUrl = data.image_url + "?t=" + Date.now();
    document.getElementById("emptyPreview").classList.add("hidden");
    document.getElementById("previewContainer").classList.remove("hidden");
    document.getElementById("stageImage").src = editedPreviewUrl;
    document.getElementById("viewBadge").textContent = "AFTER (" + data.planner_mode.toUpperCase() + ")";
    compareBtn.classList.remove("hidden");

    const dl = document.getElementById("downloadOutputBtn");
    dl.href = data.image_url;
    dl.setAttribute("download", data.filename);
    dl.classList.remove("hidden");

    document.getElementById("appliedStepsBox").innerHTML = data.plan.applied_steps
      .map((s) => `<span class="step-pill">✓ ${s}</span>`)
      .join("");
  } catch (err) {
    alert("Error: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Execute Autonomous Photo Edit";
  }
});

// Run Auto-Collage Builder
document.getElementById("collageForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!collageInput.files.length) {
    alert("Please select 1 to 9 photos for the collage.");
    return;
  }
  const btn = document.getElementById("runCollageBtn");
  btn.disabled = true;
  btn.textContent = "Composing Smart Collage...";

  const fd = new FormData();
  for (const f of collageInput.files) {
    fd.append("images", f);
  }
  fd.append("layout", document.getElementById("collageLayout").value);
  fd.append("aspect", document.getElementById("collageAspect").value);
  fd.append("gap", document.getElementById("collageGap").value);
  fd.append("bg_hex", document.getElementById("collageBg").value);
  fd.append("corner_radius", document.getElementById("collageRadius").value);
  fd.append("auto_enhance_tiles", document.getElementById("collageEnhance").checked);

  try {
    const res = await fetch("/api/collage", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Collage failed");

    editedPreviewUrl = data.image_url + "?t=" + Date.now();
    originalPreviewUrl = null;
    compareBtn.classList.add("hidden");

    document.getElementById("emptyPreview").classList.add("hidden");
    document.getElementById("previewContainer").classList.remove("hidden");
    document.getElementById("stageImage").src = editedPreviewUrl;
    document.getElementById("viewBadge").textContent = `COLLAGE (${data.tile_count} TILES • ${data.layout})`;

    const dl = document.getElementById("downloadOutputBtn");
    dl.href = data.image_url;
    dl.setAttribute("download", data.filename);
    dl.classList.remove("hidden");

    document.getElementById("appliedStepsBox").innerHTML =
      `<span class="step-pill">✓ Auto-balanced ${data.tile_count} photos</span>` +
      `<span class="step-pill">✓ Layout: ${data.layout}</span>`;
  } catch (err) {
    alert("Error: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Generate Autonomous Collage";
  }
});
