const $ = (id) => document.getElementById(id);
let clips = [];
let activeClip = null;
let toastTimer;

function formatBytes(bytes) {
  if (!bytes) return "0 MB";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / Math.pow(1024, index)).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
}
function formatDuration(seconds) {
  if (!seconds) return "—";
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  return hours ? `${hours}h ${String(minutes).padStart(2, "0")}m` : `${minutes}m ${String(secs).padStart(2, "0")}s`;
}
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[char]);
}
function showToast(message) {
  const toast = $("toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}
async function api(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}
async function refresh() {
  const query = $("searchInput").value.trim();
  clips = await api(`/api/clips?q=${encodeURIComponent(query)}`);
  renderClips();
  const stats = await api("/api/stats");
  $("statClips").textContent = stats.clips;
  $("navCount").textContent = stats.clips;
  $("resultCount").textContent = clips.length;
  $("statStorage").textContent = formatBytes(stats.bytes);
  $("statDuration").textContent = formatDuration(stats.seconds);
}
function renderClips() {
  const grid = $("clipGrid");
  grid.innerHTML = clips.map((clip) => {
    const thumb = clip.thumbnail
      ? `<img src="/thumbnails/${encodeURIComponent(clip.thumbnail)}" alt="" loading="lazy">`
      : `<span class="thumb-placeholder">◈</span>`;
    const resolution = clip.width && clip.height ? `${clip.width} × ${clip.height}` : "Metadata unavailable";
    const tags = clip.tags.slice(0, 3).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("");
    return `<article class="clip-card" data-id="${clip.id}" tabindex="0" aria-label="Open ${escapeHtml(clip.filename)}">
      <div class="clip-thumb">${thumb}<span class="clip-duration">${formatDuration(clip.duration)}</span></div>
      <div class="clip-info"><div class="clip-name" title="${escapeHtml(clip.filename)}">${escapeHtml(clip.filename)}</div>
      <div class="clip-meta"><span>${resolution}</span><span>·</span><span>${formatBytes(clip.file_size)}</span></div>
      <div class="clip-tags">${tags}</div></div></article>`;
  }).join("");
  $("emptyState").classList.toggle("visible", clips.length === 0);
  grid.style.display = clips.length === 0 ? "none" : "grid";
  grid.querySelectorAll(".clip-card").forEach((card) => {
    card.addEventListener("click", () => openClip(card.dataset.id));
    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") openClip(card.dataset.id);
    });
  });
}
function openClip(id) {
  activeClip = clips.find((clip) => clip.id === id);
  if (!activeClip) return;
  $("modalTitle").textContent = activeClip.filename;
  $("modalMetadata").textContent = [
    activeClip.width && activeClip.height ? `${activeClip.width} × ${activeClip.height}` : "Resolution unknown",
    activeClip.codec ? activeClip.codec.toUpperCase() : "Codec unknown",
    activeClip.fps || "Frame rate unknown",
    formatDuration(activeClip.duration),
    formatBytes(activeClip.file_size)
  ].join("  /  ");
  $("tagInput").value = activeClip.tags.join(", ");
  $("notesInput").value = activeClip.notes || "";
  $("modalPreview").innerHTML = `<video controls preload="metadata" src="/media/${encodeURIComponent(activeClip.stored_name)}"></video>`;
  $("detailModal").classList.add("open");
  $("detailModal").setAttribute("aria-hidden", "false");
}
function closeModal() {
  $("detailModal").classList.remove("open");
  $("detailModal").setAttribute("aria-hidden", "true");
  $("modalPreview").innerHTML = "";
  activeClip = null;
}
function chooseFiles() { $("fileInput").click(); }
async function uploadFiles(files) {
  if (!files.length) return;
  let successful = 0;
  for (const file of files) {
    const body = new FormData();
    body.append("file", file);
    showToast(`Importing ${file.name}…`);
    try {
      await api("/api/clips", { method: "POST", body });
      successful++;
    } catch (error) {
      showToast(`${file.name}: ${error.message}`);
    }
  }
  await refresh();
  if (successful) showToast(`${successful} clip${successful === 1 ? "" : "s"} imported.`);
  $("fileInput").value = "";
}
$("uploadTopBtn").addEventListener("click", chooseFiles);
$("emptyUploadBtn").addEventListener("click", chooseFiles);
$("fileInput").addEventListener("change", (event) => uploadFiles([...event.target.files]));
$("searchInput").addEventListener("input", () => {
  clearTimeout(window.searchDelay);
  window.searchDelay = setTimeout(refresh, 180);
});
$("clearSearchBtn").addEventListener("click", () => {
  $("searchInput").value = "";
  refresh();
});
$("allClipsBtn").addEventListener("click", () => {
  $("searchInput").value = "";
  refresh();
});
$("closeModal").addEventListener("click", closeModal);
$("detailModal").addEventListener("click", (event) => {
  if (event.target === $("detailModal")) closeModal();
});
$("saveClipBtn").addEventListener("click", async () => {
  if (!activeClip) return;
  try {
    await api(`/api/clips/${activeClip.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tags: $("tagInput").value, notes: $("notesInput").value })
    });
    closeModal();
    await refresh();
    showToast("Clip details saved.");
  } catch (error) { showToast(error.message); }
});
$("deleteClipBtn").addEventListener("click", async () => {
  if (!activeClip || !confirm(`Delete "${activeClip.filename}" and its stored media file?`)) return;
  try {
    await api(`/api/clips/${activeClip.id}`, { method: "DELETE" });
    closeModal();
    await refresh();
    showToast("Clip deleted.");
  } catch (error) { showToast(error.message); }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeModal();
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    $("searchInput").focus();
  }
});
refresh().catch((error) => showToast(error.message));
