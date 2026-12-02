const state = {
  avatarPath: "",
  avatarUrl: "",
  postImagePath: "",
  postImageUrl: "",
  bgVideoPath: "",
  bgmPath: "",
  samples: [],
  comments: [],
  picked: [],
};

const MAX_PICKED_COMMENTS = 4;
const MAX_COMMENT_CHARS = 240;

const $ = (id) => document.getElementById(id);

function showFetchStatus(msg, type = "info") {
  const el = $("fetchStatus");
  el.textContent = msg;
  el.className = "status-banner" + (type === "warn" ? " warn" : type === "ok" ? " ok" : "");
}

function trimComment(text) {
  const compact = (text || "").replace(/\s+/g, " ").trim();
  if (compact.length <= MAX_COMMENT_CHARS) return compact;
  let cut = compact.slice(0, MAX_COMMENT_CHARS);
  const boundary = cut.lastIndexOf(" ");
  if (boundary > MAX_COMMENT_CHARS * 0.6) cut = cut.slice(0, boundary);
  return cut.replace(/[ ,;:-]+$/, "") + "…";
}

function getPickedComments() {
  const byId = new Map(state.comments.map((c) => [c.id, c]));
  return state.picked
    .map((id) => byId.get(id))
    .filter(Boolean)
    .map((c) => ({ username: c.username, text: c.text }));
}

function getActiveComments() {
  const picked = getPickedComments();
  if (picked.length > 0) return picked;
  const replyText = $("replyText").value.trim();
  if (!replyText) return [];
  return [{ username: $("replyName").value.trim() || "netizen_vn", text: replyText }];
}

function renderLiveComments() {
  const host = $("lcComments");
  host.replaceChildren();
  for (const item of getActiveComments().slice(0, MAX_PICKED_COMMENTS)) {
    const name = (item.username || "netizen_vn").replace(/^@/, "");
    const row = document.createElement("div");
    row.className = "tc-reply";
    const avatar = document.createElement("div");
    avatar.className = "tc-reply-avatar";
    avatar.textContent = name.slice(0, 1).toUpperCase();
    const main = document.createElement("div");
    main.className = "tc-main";
    const nameEl = document.createElement("div");
    nameEl.className = "tc-name";
    nameEl.textContent = name;
    const body = document.createElement("div");
    body.className = "tc-body";
    body.textContent = trimComment(item.text);
    main.append(nameEl, body);
    row.append(avatar, main);
    host.appendChild(row);
  }
}

function togglePick(id, checked) {
  if (checked) {
    if (state.picked.length >= MAX_PICKED_COMMENTS) {
      showFetchStatus(`Chỉ chọn tối đa ${MAX_PICKED_COMMENTS} bình luận cho Card.`, "warn");
      renderCommentList();
      return;
    }
    state.picked.push(id);
  } else {
    state.picked = state.picked.filter((x) => x !== id);
  }
  renderCommentList();
  syncPreview();
}

function renderCommentList() {
  const panel = $("commentsPanel");
  const list = $("commentsList");
  const scrollTop = list.scrollTop;
  list.replaceChildren();
  if (state.comments.length === 0) {
    panel.classList.add("hidden");
    return;
  }
  panel.classList.remove("hidden");
  $("commentsTitle").textContent = `Bình luận đã quét (${state.comments.length})`;

  for (const c of state.comments) {
    const isPicked = state.picked.includes(c.id);
    const li = document.createElement("li");
    const label = document.createElement("label");
    label.className = "comment-row" + (isPicked ? " selected" : "");

    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = isPicked;
    box.addEventListener("change", () => togglePick(c.id, box.checked));

    const body = document.createElement("div");
    body.className = "comment-body";

    const meta = document.createElement("div");
    meta.className = "comment-meta";
    const author = document.createElement("strong");
    author.textContent = `@${c.username}`;
    const likes = document.createElement("span");
    likes.textContent = `♡ ${c.likes}`;
    meta.append(author, likes);
    if (c.is_author) {
      const tag = document.createElement("span");
      tag.className = "comment-tag";
      tag.textContent = "Tác giả";
      meta.appendChild(tag);
    }
    if (isPicked) {
      const order = document.createElement("span");
      order.className = "comment-tag";
      order.textContent = `Thứ ${state.picked.indexOf(c.id) + 1}`;
      meta.appendChild(order);
    }

    const text = document.createElement("div");
    text.className = "comment-text";
    text.textContent = c.text;

    body.append(meta, text);
    label.append(box, body);
    li.appendChild(label);
    list.appendChild(li);
  }
  list.scrollTop = scrollTop;
}

function autoPickComments() {
  const count = Number($("autoPickCount").value);
  const ranked = state.comments
    .filter((c) => !c.is_author)
    .sort((a, b) => b.likes_count - a.likes_count);
  state.picked = ranked.slice(0, count).map((c) => c.id);
  renderCommentList();
  syncPreview();
}

function syncPreview() {
  $("serverCardImg").classList.add("hidden");
  $("liveCard").classList.remove("hidden");

  const theme = $("cardTheme").value;
  $("liveCard").className = `threads-card theme-${theme}`;

  const pos = $("cardPosition").value;
  $("phoneCardWrap").className = `phone-card-wrap pos-${pos}`;

  const name = $("displayName").value.trim() || "Threads";
  const handle = ($("username").value.trim() || "threads").replace(/^@/, "");
  const part = $("partLabel").value.trim();

  $("lcName").textContent = name;
  $("lcHandle").textContent = `@${handle}`;
  $("lcBadge").classList.toggle("hidden", !$("verified").checked);
  $("lcPart").textContent = part;
  $("lcPart").classList.toggle("hidden", !part);
  $("lcText").textContent = $("postText").value;

  $("lcLikes").textContent = $("likes").value || "0";
  $("lcReplies").textContent = $("replies").value || "0";
  $("lcReposts").textContent = $("reposts").value || "0";

  const avEl = $("lcAvatar");
  if (state.avatarUrl) {
    avEl.textContent = "";
    avEl.style.backgroundImage = `url(${state.avatarUrl})`;
  } else {
    avEl.style.backgroundImage = "";
    avEl.textContent = name.slice(0, 1).toUpperCase();
  }

  if (state.postImageUrl) {
    $("lcPostImg").src = state.postImageUrl;
    $("lcPostImg").classList.remove("hidden");
  } else {
    $("lcPostImg").classList.add("hidden");
  }

  renderLiveComments();

  const bg = $("phoneBg");
  bg.className = `phone-bg bg-${$("bgPreset").value}`;
  const dim = Number($("bgDim").value) / 100;
  const blur = Number($("bgBlur").value);
  $("phoneDimOverlay").style.background = `rgba(0,0,0,${dim.toFixed(2)})`;
  $("phoneBgVideo").style.filter = blur > 0 ? `blur(${(blur * 0.4).toFixed(1)}px)` : "";

  const subBox = $("phoneSubPreview");
  const subStyle = $("subtitleStyle").value;
  const accent = $("accentColor").value;
  const marginV = Number($("subMarginV").value);
  subBox.className = `phone-sub-preview style-${subStyle}`;
  subBox.style.bottom = `${Math.round((marginV / 1920) * 100)}%`;
  const activeSpan = subBox.querySelector(".sub-word.active");
  if (activeSpan) {
    activeSpan.style.color = subStyle === "karaoke" ? accent : "#ffffff";
  }

  $("bgDimVal").textContent = `${$("bgDim").value}%`;
  $("bgBlurVal").textContent = $("bgBlur").value;
  $("bgmVolVal").textContent = `${$("bgmVolume").value}%`;
  const rate = Number($("ratePct").value);
  $("ratePctVal").textContent = `${rate >= 0 ? "+" : ""}${rate}%`;
  $("subMarginVal").textContent = `${marginV}px`;
}

function applySample(sample) {
  $("displayName").value = sample.display_name || "";
  $("username").value = sample.username || "";
  $("verified").checked = Boolean(sample.verified);
  $("timestamp").value = sample.timestamp || "2h";
  $("partLabel").value = sample.part_label || "";
  $("postText").value = sample.text || "";
  $("likes").value = sample.likes || "12.4K";
  $("replies").value = sample.replies || "486";
  $("reposts").value = sample.reposts || "1.8K";
  $("replyName").value = sample.reply_name || "";
  $("replyText").value = sample.reply_text || "";
  syncPreview();
}

function buildPayload() {
  return {
    display_name: $("displayName").value.trim(),
    username: $("username").value.trim(),
    verified: $("verified").checked,
    timestamp: $("timestamp").value.trim(),
    part_label: $("partLabel").value.trim(),
    text: $("postText").value.trim(),
    tts_text: $("ttsText").value.trim(),
    likes: $("likes").value.trim(),
    replies: $("replies").value.trim(),
    reposts: $("reposts").value.trim(),
    reply_name: $("replyName").value.trim(),
    reply_text: $("replyText").value.trim(),
    comments: getPickedComments(),
    read_reply: $("readReply").checked,
    theme: $("cardTheme").value,
    avatar_path: state.avatarPath,
    post_image_path: state.postImagePath,
    bg_preset: $("bgPreset").value,
    bg_video_path: state.bgVideoPath,
    bg_dim: Number($("bgDim").value) / 100,
    bg_blur: Number($("bgBlur").value),
    bgm_path: state.bgmPath,
    bgm_volume: Number($("bgmVolume").value) / 100,
    voice: $("voiceSelect").value,
    rate_pct: Number($("ratePct").value),
    subtitle_style: $("subtitleStyle").value,
    accent_color: $("accentColor").value,
    subtitle_margin_v: Number($("subMarginV").value),
    card_position: $("cardPosition").value,
    card_mode: $("cardMode").value,
  };
}

async function uploadFile(file, kind) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`/api/upload?kind=${encodeURIComponent(kind)}`, {
    method: "POST",
    body: fd,
  });
  if (!res.ok) throw new Error("Upload thất bại");
  return await res.json();
}

function renderRecentOutputs(list) {
  const ul = $("recentOutputs");
  if (!list || list.length === 0) {
    ul.innerHTML = '<li class="empty">Chưa có video nào.</li>';
    return;
  }
  ul.innerHTML = "";
  for (const item of list) {
    const li = document.createElement("li");
    const nameSpan = document.createElement("span");
    nameSpan.textContent = `${item.name} (${item.size_mb} MB)`;
    const actions = document.createElement("div");
    actions.style.display = "flex";
    actions.style.gap = "8px";

    const playBtn = document.createElement("a");
    playBtn.href = "#";
    playBtn.textContent = "Xem";
    playBtn.onclick = (e) => {
      e.preventDefault();
      openVideoTab(item.url, `Đang phát: ${item.name} (${item.size_mb} MB)`);
    };

    const dl = document.createElement("a");
    dl.href = item.url;
    dl.download = item.name;
    dl.textContent = "Tải";

    actions.append(playBtn, dl);
    li.append(nameSpan, actions);
    ul.appendChild(li);
  }
}

function openVideoTab(url, metaText) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === "video"));
  $("tabMockup").classList.add("hidden");
  $("tabVideo").classList.remove("hidden");
  $("finalVideoPlayer").src = url;
  $("renderMetaText").textContent = metaText;
  $("btnDownloadMp4").href = url;
  $("btnDownloadMp4").classList.remove("hidden");
}

function openMockupTab() {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === "mockup"));
  $("tabVideo").classList.add("hidden");
  $("tabMockup").classList.remove("hidden");
}

async function refreshConfig() {
  const res = await fetch("/api/config");
  const data = await res.json();

  const vSel = $("voiceSelect");
  vSel.innerHTML = "";
  for (const v of data.voices) {
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = v.label;
    vSel.appendChild(opt);
  }

  const bSel = $("bgPreset");
  bSel.innerHTML = "";
  for (const b of data.backgrounds) {
    const opt = document.createElement("option");
    opt.value = b.id;
    opt.textContent = b.label;
    bSel.appendChild(opt);
  }

  state.samples = data.samples || [];
  const pills = $("samplePills");
  pills.innerHTML = "";
  state.samples.forEach((s, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "sample-pill";
    btn.textContent = s.label;
    btn.onclick = () => applySample(s);
    pills.appendChild(btn);
    if (idx === 0 && !$("postText").value) {
      applySample(s);
    }
  });

  renderRecentOutputs(data.recent_outputs);
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.tab === "video") {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      $("tabMockup").classList.add("hidden");
      $("tabVideo").classList.remove("hidden");
    } else {
      openMockupTab();
    }
  });
});

[
  "displayName",
  "username",
  "verified",
  "timestamp",
  "partLabel",
  "postText",
  "likes",
  "replies",
  "reposts",
  "replyName",
  "replyText",
  "cardTheme",
  "cardPosition",
  "bgPreset",
  "bgDim",
  "bgBlur",
  "bgmVolume",
  "ratePct",
  "subtitleStyle",
  "accentColor",
  "subMarginV",
].forEach((id) => {
  $(id).addEventListener("input", syncPreview);
  $(id).addEventListener("change", syncPreview);
});

$("btnFetchUrl").addEventListener("click", async () => {
  const url = $("threadsUrl").value.trim();
  if (!url) {
    showFetchStatus("Hãy dán link bài viết Threads trước.", "warn");
    return;
  }
  const deep = $("deepScan").checked;
  $("btnFetchUrl").disabled = true;
  showFetchStatus(
    deep
      ? "Đang quét bài viết và bình luận bằng trình duyệt ngầm (có thể mất 20-40 giây)..."
      : "Đang kết nối tới Threads để lấy nội dung..."
  );
  try {
    const res = await fetch("/api/fetch-threads", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, deep }),
    });
    const data = await res.json();
    if (data.ok) {
      $("displayName").value = data.display_name || data.username || "";
      $("username").value = data.username || "";
      $("verified").checked = Boolean(data.verified);
      $("postText").value = data.text || "";
      $("likes").value = data.likes || "12.4K";
      $("replies").value = data.replies || "486";
      $("reposts").value = data.reposts || "1.8K";
      if (data.avatar_path) {
        state.avatarPath = data.avatar_path;
        state.avatarUrl = `/uploads/${data.avatar_path.split(/[\\/]/).pop()}`;
        $("btnClearAvatar").classList.remove("hidden");
      }
      if (data.post_image_path) {
        state.postImagePath = data.post_image_path;
        state.postImageUrl = `/uploads/${data.post_image_path.split(/[\\/]/).pop()}`;
        $("btnClearPostImage").classList.remove("hidden");
      }
      state.comments = Array.isArray(data.comments) ? data.comments : [];
      state.picked = [];
      showFetchStatus(data.message, state.comments.length > 0 ? "ok" : "warn");
      autoPickComments();
    } else {
      if (data.username) $("username").value = data.username;
      if (data.display_name) $("displayName").value = data.display_name;
      state.comments = [];
      state.picked = [];
      renderCommentList();
      showFetchStatus(data.message || "Không lấy được nội dung từ link này.", "warn");
      syncPreview();
    }
  } catch (err) {
    showFetchStatus("Lỗi mạng khi lấy bài Threads: " + err.message, "warn");
  } finally {
    $("btnFetchUrl").disabled = false;
  }
});

$("btnAutoPick").addEventListener("click", autoPickComments);

$("btnClearPicks").addEventListener("click", () => {
  state.picked = [];
  renderCommentList();
  syncPreview();
});

$("autoPickCount").addEventListener("change", () => {
  if (state.comments.length > 0) autoPickComments();
});

$("avatarFile").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const up = await uploadFile(file, "avatar");
  state.avatarPath = up.path;
  state.avatarUrl = up.url;
  $("btnClearAvatar").classList.remove("hidden");
  syncPreview();
});

$("btnClearAvatar").addEventListener("click", () => {
  state.avatarPath = "";
  state.avatarUrl = "";
  $("avatarFile").value = "";
  $("btnClearAvatar").classList.add("hidden");
  syncPreview();
});

$("postImageFile").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const up = await uploadFile(file, "postimg");
  state.postImagePath = up.path;
  state.postImageUrl = up.url;
  $("btnClearPostImage").classList.remove("hidden");
  syncPreview();
});

$("btnClearPostImage").addEventListener("click", () => {
  state.postImagePath = "";
  state.postImageUrl = "";
  $("postImageFile").value = "";
  $("btnClearPostImage").classList.add("hidden");
  syncPreview();
});

$("bgVideoFile").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  $("bgVideoLabel").textContent = "Đang tải video nền lên...";
  const up = await uploadFile(file, "bgvideo");
  state.bgVideoPath = up.path;
  $("bgVideoLabel").textContent = `Đã chọn: ${up.filename} (${up.size_mb} MB)`;
  $("btnClearBgVideo").classList.remove("hidden");
  $("phoneBgVideo").src = up.url;
  $("phoneBgVideo").classList.remove("hidden");
  syncPreview();
});

$("btnClearBgVideo").addEventListener("click", () => {
  state.bgVideoPath = "";
  $("bgVideoFile").value = "";
  $("bgVideoLabel").textContent = "Đang dùng nền động tích hợp";
  $("btnClearBgVideo").classList.add("hidden");
  $("phoneBgVideo").src = "";
  $("phoneBgVideo").classList.add("hidden");
  syncPreview();
});

$("bgmFile").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  $("bgmLabel").textContent = "Đang tải nhạc nền...";
  const up = await uploadFile(file, "bgm");
  state.bgmPath = up.path;
  $("bgmLabel").textContent = `Nhạc nền: ${up.filename} (${up.size_mb} MB)`;
  $("btnClearBgm").classList.remove("hidden");
});

$("btnClearBgm").addEventListener("click", () => {
  state.bgmPath = "";
  $("bgmFile").value = "";
  $("bgmLabel").textContent = "Chưa chọn nhạc nền";
  $("btnClearBgm").classList.add("hidden");
});

$("btnPreviewCard").addEventListener("click", async () => {
  const btn = $("btnPreviewCard");
  btn.disabled = true;
  try {
    const res = await fetch("/api/preview-card", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(buildPayload()),
    });
    const data = await res.json();
    if (data.ok) {
      openMockupTab();
      $("liveCard").classList.add("hidden");
      $("serverCardImg").src = `${data.url}?t=${Date.now()}`;
      $("serverCardImg").classList.remove("hidden");
    }
  } finally {
    btn.disabled = false;
  }
});

$("btnRender").addEventListener("click", async () => {
  const payload = buildPayload();
  if (!payload.text) {
    alert("Hãy nhập nội dung bài Threads trước khi xuất video!");
    return;
  }
  $("btnRender").disabled = true;
  $("renderProgress").classList.remove("hidden");
  try {
    const res = await fetch("/api/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Render thất bại");
    }
    openVideoTab(
      `${data.output_url}?t=${Date.now()}`,
      `Hoàn tất! Thời lượng: ${data.duration_sec}s • ${data.word_count} từ phụ đề.`
    );
    await refreshConfig();
  } catch (err) {
    alert("Lỗi khi xuất video: " + err.message);
  } finally {
    $("btnRender").disabled = false;
    $("renderProgress").classList.add("hidden");
  }
});

refreshConfig();
