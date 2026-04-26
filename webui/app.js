/* global vis, marked, DOMPurify, renderMathInElement, katex */

const $ = (id) => document.getElementById(id);

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

/** 元数据表 + meta_json，不含正文 detail */
function knowledgeMetaToMarkdown(meta, knowledgeId) {
  if (!meta || typeof meta !== "object") return "";
  const chunks = [];
  const lines = [];
  if (meta.bookTitle) lines.push(`- **书名**：${meta.bookTitle}`);
  if (meta.chapterTitle) lines.push(`- **章标题**：${meta.chapterTitle}`);
  if (meta.sectionTitle) lines.push(`- **节标题**：${meta.sectionTitle}`);
  if (meta.sectionVersion) lines.push(`- **节结构版本**：${meta.sectionVersion}`);
  if (knowledgeId != null) lines.push(`- **知识点 id**：${knowledgeId}`);
  if (lines.length) chunks.push(`## 元数据\n\n${lines.join("\n")}`);
  if (meta.extras && typeof meta.extras === "object" && Object.keys(meta.extras).length) {
    chunks.push(
      `### 节级扩展（meta_json）\n\n\`\`\`json\n${JSON.stringify(meta.extras, null, 2)}\n\`\`\``
    );
  }
  return chunks.length ? chunks.join("\n\n---\n\n") : "";
}

/** 将知识点扩展 JSON（v2）转为 Markdown，不含 title/summary（摘要单独展示） */
function knowledgeDetailToMarkdown(d) {
  if (!d || typeof d !== "object") return "";
  const parts = [];
  const bullets = (arr) =>
    Array.isArray(arr) && arr.length
      ? arr.map((x) => `- ${String(x)}`).join("\n")
      : "";

  if (d.conclusion) parts.push(`## 结论\n\n${d.conclusion}`);
  const cond = bullets(d.conditions);
  if (cond) parts.push(`## 适用条件\n\n${cond}`);
  const defs = bullets(d.definitions);
  if (defs) parts.push(`## 定义与约定\n\n${defs}`);
  const expl = bullets(d.explanation);
  if (expl) parts.push(`## 讲解要点\n\n${expl}`);
  const mis = bullets(d.misconceptions);
  if (mis) parts.push(`## 常见误区\n\n${mis}`);
  if (d.example) parts.push(`## 例子\n\n${String(d.example)}`);
  if (Array.isArray(d.evidence) && d.evidence.length) {
    const ev = d.evidence
      .map((e) => {
        if (!e || typeof e !== "object") return "";
        const q = String(e.quote || "").trim();
        const w = e.why ? `\n\n*依据说明*：${e.why}` : "";
        if (!q) return "";
        return `> ${q.split("\n").join("\n> ")}${w}`;
      })
      .filter(Boolean)
      .join("\n\n");
    if (ev) parts.push(`## 原文证据\n\n${ev}`);
  }
  if (Array.isArray(d.self_check) && d.self_check.length) {
    const sc = d.self_check
      .map((x, i) => {
        if (!x || typeof x !== "object") return "";
        const q = x.question || "";
        const a = x.answer_key || "";
        if (!q && !a) return "";
        return `**${i + 1}.** ${q}\n\n*参考答案要点*：${a}`;
      })
      .filter(Boolean)
      .join("\n\n");
    if (sc) parts.push(`## 自测\n\n${sc}`);
  }
  if (Array.isArray(d.extensions) && d.extensions.length) {
    const ex = d.extensions
      .map((x) => {
        if (!x || typeof x !== "object") return "";
        const kind = x.kind ? `【${x.kind}】` : "";
        return `- ${kind} ${x.content || ""}`.trim();
      })
      .filter(Boolean)
      .join("\n");
    if (ex) parts.push(`## 拓展\n\n${ex}`);
  }
  if (d.quality && typeof d.quality === "object") {
    const q = d.quality;
    const rows = [
      ["综合", q.overall],
      ["证据支撑", q.evidence_support],
      ["逻辑一致", q.logic_coherence],
      ["可教性", q.teachability],
      ["实用性", q.usefulness],
      ["拓展克制", q.extension_restraint],
    ]
      .filter(([, v]) => v != null && v !== "")
      .map(([a, b]) => `| ${a} | ${b} |`);
    if (rows.length) {
      parts.push(`## 质量评分\n\n| 维度 | 分数 |\n| --- | --- |\n${rows.join("\n")}`);
    }
    if (Array.isArray(q.issues) && q.issues.length) {
      parts.push(`### 待改进\n\n${bullets(q.issues)}`);
    }
  }
  if (d.chunk_quality && typeof d.chunk_quality === "object") {
    const c = d.chunk_quality;
    if (c.overall != null) {
      parts.push(
        `## 本切片总评\n\n整体 **${c.overall}**${c.notes ? ` — ${c.notes}` : ""}`
      );
    }
  }
  return parts.join("\n\n---\n\n");
}

/** 块级公式：先 KaTeX，避免 marked 把式子里的 _ 当成斜体破坏 LaTeX */
function renderKatexDisplay(tex) {
  const t = String(tex ?? "").trim();
  if (!t) return "";
  if (typeof katex === "undefined") {
    return `<pre class="md-fallback">${escapeHtml(tex)}</pre>`;
  }
  try {
    return katex.renderToString(t, {
      displayMode: true,
      throwOnError: false,
      strict: false,
    });
  } catch (_) {
    return `<pre class="md-fallback">${escapeHtml(tex)}</pre>`;
  }
}

/**
 * 将全文按 $$…$$ 切成「Markdown 段」与「独立块公式」；
 * 公式段不经 marked，行内 $…$ / \\(…\\) 仍交给 auto-render。
 */
function renderMarkdown(md) {
  const raw = String(md || "");
  if (!raw.trim()) return "<p>（空内容）</p>";
  if (typeof marked === "undefined" || typeof DOMPurify === "undefined") {
    return `<pre class="md-fallback">${escapeHtml(raw)}</pre>`;
  }
  try {
    const pieces = [];
    const re = /\\$\\$\\s*([\\s\\S]*?)\\s*\\$\\$/g;
    let last = 0;
    let m;
    while ((m = re.exec(raw)) !== null) {
      if (m.index > last) {
        pieces.push({ kind: "md", text: raw.slice(last, m.index) });
      }
      pieces.push({ kind: "display", tex: m[1] });
      last = m.index + m[0].length;
    }
    if (last < raw.length) {
      pieces.push({ kind: "md", text: raw.slice(last) });
    }

    const htmlParts = pieces.map((p) => {
      if (p.kind === "display") {
        return renderKatexDisplay(p.tex);
      }
      const mdHtml = marked.parse(p.text, { breaks: true, gfm: true });
      return DOMPurify.sanitize(mdHtml, {
        USE_PROFILES: { html: true },
        ADD_ATTR: ["target", "rel"],
      });
    });

    const wrap = document.createElement("div");
    wrap.className = "md-render-root";
    wrap.innerHTML = htmlParts.join("");

    if (typeof renderMathInElement === "function") {
      try {
        renderMathInElement(wrap, {
          delimiters: [
            { left: "$$", right: "$$", display: true },
            { left: "$", right: "$", display: false },
            { left: "\\(", right: "\\)", display: false },
            { left: "\\[", right: "\\]", display: true },
          ],
          throwOnError: false,
          strict: false,
        });
      } catch (_) {
        /* 保留未识别公式为原文 */
      }
    }
    return wrap.innerHTML;
  } catch (_) {
    return `<pre class="md-fallback">${escapeHtml(raw)}</pre>`;
  }
}

/** 切片 Markdown 里相对路径图片在 /ui/ 下会被解析成 /ui/images/…，改为走 section-asset */
function rewriteSliceImagesHost(container, ctx) {
  if (!ctx || !container) return;
  const { courseId, chapterId, sectionId } = ctx;
  const base = `/stu/courses/${courseId}/outline/section-asset?chapterId=${chapterId}&sectionId=${sectionId}&rel=`;
  container.querySelectorAll("img[src]").forEach((img) => {
    let src = (img.getAttribute("src") || "").trim();
    if (!src) return;
    if (/^https?:\\/\\//i.test(src) || src.startsWith("data:") || src.startsWith("blob:"))
      return;
    if (src.startsWith("/stu/") || src.startsWith("/teacher/")) return;
    if (src.startsWith("/")) return;
    if (src.startsWith("./")) src = src.slice(2);
    img.setAttribute("src", base + encodeURIComponent(src.replace(/\\\\/g, "/")));
  });
}

function trunc(s, n) {
  if (!s) return "";
  s = String(s);
  return s.length <= n ? s : s.slice(0, n - 1) + "…";
}

async function apiGet(path) {
  const r = await fetch(path);
  const j = await r.json();
  if (j.code !== 0) throw new Error(j.message || "请求失败");
  return j.data;
}

async function apiPostJson(path, body) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const j = await r.json();
  if (j.code !== 0) throw new Error(j.message || "请求失败");
  return j.data;
}

/** multipart：字段 file，与 POST /upload/{courseId} 一致 */
async function apiUploadPdf(courseId, file) {
  const fd = new FormData();
  fd.append("file", file, file.name);
  const r = await fetch(`/upload/${courseId}`, {
    method: "POST",
    body: fd,
  });
  const j = await r.json();
  if (j.code !== 0) throw new Error(j.message || "上传或解析失败");
  return j.data;
}

function setUploadStatus(msg, isError) {
  const el = $("uploadStatus");
  if (!el) return;
  el.textContent = msg || "";
  el.classList.toggle("is-error", !!isError);
}

function cidNode(courseId) {
  return `c-${courseId}`;
}
function chNode(courseId, chapterId) {
  return `ch-${courseId}-${chapterId}`;
}
function secNode(courseId, chapterId, sectionId) {
  return `s-${courseId}-${chapterId}-${sectionId}`;
}
function knNode(knowledgeDbId) {
  return `k-${knowledgeDbId}`;
}
function edgeChToSec(chId, secId) {
  return `ech-${chId}__${secId}`;
}
function edgeSecToKn(secId, knId) {
  return `esk-${secId}__${knId}`;
}

let network = null;
let nodesDS = null;
let edgesDS = null;
/** 当前图对应的 courseId（供折叠逻辑用） */
let graphCourseId = null;

/** 有时同一次点击会被 vis/canvas 触发两次（触控/重绘边缘场景），做一个轻量去抖 */
let _lastNodeClick = { id: null, t: 0 };

/** 刷新后恢复 UI：5 分钟内有效，每次保存续期 */
const UI_SESSION_KEY = "yunxiao_webui_session";
const UI_SESSION_TTL_MS = 5 * 60 * 1000;
let _pendingRestoreView = null;

function _uiSessionToken() {
  try {
    if (typeof crypto !== "undefined" && crypto.randomUUID) return crypto.randomUUID();
  } catch (_) {
    /* ignore */
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

function readUiSession() {
  try {
    const raw = sessionStorage.getItem(UI_SESSION_KEY);
    if (!raw) return null;
    const o = JSON.parse(raw);
    if (!o || typeof o.exp !== "number" || Date.now() > o.exp) {
      sessionStorage.removeItem(UI_SESSION_KEY);
      return null;
    }
    return o;
  } catch (_) {
    try {
      sessionStorage.removeItem(UI_SESSION_KEY);
    } catch (__) {
      /* ignore */
    }
    return null;
  }
}

function saveUiSession() {
  const courseId = ($("courseSelect") && $("courseSelect").value) || "";
  if (!courseId) {
    try {
      sessionStorage.removeItem(UI_SESSION_KEY);
    } catch (_) {
      /* ignore */
    }
    return;
  }
  const now = Date.now();
  let view = null;
  if (network) {
    try {
      view = {
        scale: network.getScale(),
        position: network.getViewPosition(),
      };
    } catch (_) {
      view = null;
    }
  }
  const payload = {
    token: _uiSessionToken(),
    exp: now + UI_SESSION_TTL_MS,
    courseId: String(courseId),
    view,
  };
  try {
    sessionStorage.setItem(UI_SESSION_KEY, JSON.stringify(payload));
  } catch (_) {
    /* ignore */
  }
}

function restoreUiSessionBeforeRefresh() {
  const s = readUiSession();
  _pendingRestoreView = s && s.view ? s.view : null;
  if (!s || !s.courseId) return;
  const sel = $("courseSelect");
  if (!sel) return;
  const ok = Array.from(sel.options).some((o) => o.value === String(s.courseId));
  if (ok) sel.value = String(s.courseId);
}

/** 点击节点后把视图拉回初始「全景」；图结构有变时稍晚再 fit，等 vis 更新完 */
function fitCanvasToOriginal(opts) {
  const n = network;
  if (!n) return;
  const delay = typeof opts?.delayMs === "number" ? opts.delayMs : 0;
  const run = () => {
    if (!network) return;
    try {
      network.fit({
        animation: { duration: 260, easingFunction: "easeInOutQuad" },
      });
    } catch (_) {
      try {
        network.fit();
      } catch (__) {
        /* ignore */
      }
    }
    scheduleSaveUiSession();
  };
  if (delay > 0) setTimeout(run, delay);
  else requestAnimationFrame(() => requestAnimationFrame(run));
}

/** 与 buildGraph 中 interaction 一致；Escape 恢复拖拽时需写回，避免被合并成默认 zoom */
const GRAPH_INTERACTION_STATIC = {
  hover: true,
  tooltipDelay: 80,
  zoomView: false,
  dragView: true,
  dragNodes: true,
  multiselect: false,
};

function attachGraphWheelZoom(container) {
  if (container.dataset.yunxiaoWheelZoom === "1") return;
  container.dataset.yunxiaoWheelZoom = "1";
  container.addEventListener(
    "wheel",
    (e) => {
      const n = network;
      if (!n) return;
      e.preventDefault();
      e.stopPropagation();
      let s;
      try {
        s = n.getScale();
      } catch (_) {
        return;
      }
      const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
      let ns = s * factor;
      ns = Math.min(4, Math.max(0.05, ns));
      try {
        n.moveTo({ scale: ns, animation: false });
      } catch (_) {
        /* ignore */
      }
      scheduleSaveUiSession();
    },
    { passive: false, capture: true }
  );
}

/** 每次 new Network 后 canvas 会重建，须在 canvas 上拦截双击（比外层 div 更靠前） */
function attachVisCanvasBlockDoubleClick(container) {
  const cv = container.querySelector("canvas");
  if (!cv) return;
  if (cv.dataset.yunxiaoBlockDbl === "1") return;
  cv.dataset.yunxiaoBlockDbl = "1";
  const block = (e) => {
    e.preventDefault();
    e.stopImmediatePropagation();
  };
  cv.addEventListener("dblclick", block, true);
}

function pulseDragNodesToUnstick() {
  const n = network;
  if (!n) return;
  try {
    n.setOptions({ interaction: { ...GRAPH_INTERACTION_STATIC, dragNodes: false } });
    setTimeout(() => {
      try {
        n.setOptions({ interaction: { ...GRAPH_INTERACTION_STATIC, dragNodes: true } });
      } catch (_) {
        /* ignore */
      }
    }, 0);
  } catch (_) {
    /* ignore */
  }
}

if (typeof window !== "undefined" && !window.__yunxiaoVisEsc) {
  window.__yunxiaoVisEsc = true;
  window.addEventListener(
    "keydown",
    (e) => {
      if (e.key !== "Escape") return;
      if (!network) return;
      try {
        window.getSelection()?.removeAllRanges?.();
      } catch (_) {
        /* ignore */
      }
      try {
        network.selectNodes([]);
      } catch (_) {
        /* ignore */
      }
      pulseDragNodesToUnstick();
    },
    true
  );
}

const knowledgeByNode = new Map();
const nodeInfoById = new Map();
/** 节节点 id → 知识点列表 */
const knowledgeBySection = new Map();
/** 章节点 id → 该章下节 API 对象列表 */
const sectionsByChapter = new Map();
const expandedSections = new Set();
const expandedChapters = new Set();
let chaptersData = [];

/** 拖拽松手后的 click 抑制（避免误展开/加载） */
let _suppressClickAfterDragNodeId = null;
let _suppressClickAfterDragTimer = null;

function clearSuppressClickAfterDrag() {
  _suppressClickAfterDragNodeId = null;
  if (_suppressClickAfterDragTimer) {
    clearTimeout(_suppressClickAfterDragTimer);
    _suppressClickAfterDragTimer = null;
  }
}

function armSuppressClickAfterDrag(nodeId) {
  if (_suppressClickAfterDragTimer) clearTimeout(_suppressClickAfterDragTimer);
  _suppressClickAfterDragNodeId = nodeId;
  _suppressClickAfterDragTimer = setTimeout(() => {
    _suppressClickAfterDragNodeId = null;
    _suppressClickAfterDragTimer = null;
  }, 480);
}

/** 层级排版参数；短暂启用后关闭 hierarchical，便于节点自由拖拽 */
const HIER_LAYOUT_OPTS = {
  enabled: true,
  direction: "LR",
  sortMethod: "directed",
  levelSeparation: 320,
  nodeSpacing: 175,
  treeSpacing: 165,
  blockShifting: true,
  edgeMinimization: true,
  parentCentralization: true,
};

/**
 * hierarchical 再次打开时，若节点上 level 不完整会抛错；动态展开改用手动坐标。
 * @param {string} parentId
 * @param {object[]} childSpecs vis 节点对象（勿含 level）
 * @param {number} gapX 相对父节点向右偏移
 * @param {number} rowGap 子节点纵向间距
 */
function placeNodesRightOfParent(parentId, childSpecs, gapX, rowGap) {
  let px = 0;
  let py = 0;
  try {
    const pos = network.getPositions([parentId])[parentId];
    if (pos && typeof pos.x === "number" && typeof pos.y === "number") {
      px = pos.x;
      py = pos.y;
    }
  } catch (_) {
    /* ignore */
  }
  const n = childSpecs.length;
  const mid = (n - 1) / 2;
  return childSpecs.map((spec, i) => ({
    ...spec,
    x: px + gapX,
    y: py + (i - mid) * rowGap,
  }));
}

function clearDetail() {
  $("detailTitle").textContent = "";
  $("detailMeta").textContent = "";
  const db = $("detailBody");
  db.textContent = "";
  db.innerHTML = "";
  db.classList.remove("markdown-body");
  $("detailSliceHeading").style.display = "none";
  $("detailEmpty").style.display = "block";
  $("detailTitle").style.display = "none";
  $("detailMeta").style.display = "none";
  $("detailBody").style.display = "none";
}

/**
 * @param {{ title?: string, meta?: string, body?: string, bodyMarkdown?: string, showSliceHeading?: boolean, sliceAssetCtx?: { courseId: number, chapterId: number, sectionId: number } }} p
 */
function showDetail(p) {
  const { title, meta, body, bodyMarkdown, showSliceHeading, sliceAssetCtx } = p;
  $("detailEmpty").style.display = "none";
  $("detailTitle").style.display = "block";
  $("detailTitle").textContent = title || "";
  $("detailMeta").style.display = meta ? "block" : "none";
  $("detailMeta").textContent = meta || "";

  const sh = $("detailSliceHeading");
  if (showSliceHeading) {
    sh.style.display = "block";
  } else {
    sh.style.display = "none";
  }

  const db = $("detailBody");
  if (bodyMarkdown !== undefined && bodyMarkdown !== null) {
    db.style.display = "block";
    db.classList.add("markdown-body");
    db.innerHTML = renderMarkdown(bodyMarkdown);
    rewriteSliceImagesHost(db, sliceAssetCtx);
  } else if (body != null && body !== "") {
    db.style.display = "block";
    db.classList.remove("markdown-body");
    db.textContent = body;
  } else {
    db.style.display = "none";
    db.innerHTML = "";
    db.classList.remove("markdown-body");
  }
}

function chapterBaseLabel(title, nSec, expanded) {
  const t = trunc(title, 22);
  if (!nSec) return `${t}\n（无节）`;
  const hint = expanded ? "点击收起本节列表" : "点击展开本节列表";
  return `${t}\n${expanded ? "▼" : "▶"} ${nSec} 节 · ${hint}`;
}

function sectionBaseLabel(title, count, expanded) {
  const t = trunc(title, 22);
  if (!count) return t;
  const hint = expanded ? "点击收起知识点" : "点击展开知识点";
  return `${t}\n${expanded ? "▼" : "▶"} ${count} 条 · ${hint}`;
}

function knNodeSpec(kn) {
  const id = knNode(kn.id);
  knowledgeByNode.set(id, kn);
  return {
    id,
    label: trunc(kn.title, 24),
    group: "knowledge",
    shape: "box",
    margin: 20,
    widthConstraint: { maximum: 200 },
    font: { size: 11, multi: true, color: "#1e4033" },
    color: {
      background: "#e6faf4",
      border: "#2a9d8f",
      highlight: { background: "#d0f5eb", border: "#1d7a6f" },
    },
    borderWidth: 1.5,
  };
}

/** 收起某节下的知识点（不删节节点） */
function collapseSectionKnowledge(secNodeId) {
  if (!nodesDS || !edgesDS) return;
  const list = knowledgeBySection.get(secNodeId);
  if (!list?.length || !expandedSections.has(secNodeId)) return;

  const info = nodeInfoById.get(secNodeId);
  const title = info?.title || "节";
  const rmNodes = [];
  const rmEdges = [];
  for (const kn of list) {
    const kid = knNode(kn.id);
    rmNodes.push(kid);
    rmEdges.push(edgeSecToKn(secNodeId, kid));
  }
  nodesDS.remove(rmNodes);
  edgesDS.remove(rmEdges);
  expandedSections.delete(secNodeId);
  nodesDS.update({
    id: secNodeId,
    label: sectionBaseLabel(title, list.length, false),
  });
}

function toggleSectionKnowledge(secNodeId) {
  if (!nodesDS || !edgesDS) return;
  const list = knowledgeBySection.get(secNodeId);
  const expanded = expandedSections.has(secNodeId);
  const info = nodeInfoById.get(secNodeId);
  const title = info?.title || "节";

  if (!list?.length) {
    return false;
  }

  if (expanded) {
    collapseSectionKnowledge(secNodeId);
  } else {
    const addNodes = [];
    const addEdges = [];
    const newIds = [secNodeId];
    for (const kn of list) {
      const kid = knNode(kn.id);
      newIds.push(kid);
      addNodes.push(knNodeSpec(kn));
      addEdges.push({
        id: edgeSecToKn(secNodeId, kid),
        from: secNodeId,
        to: kid,
        arrows: "to",
      });
    }
    const placed = placeNodesRightOfParent(secNodeId, addNodes, 300, 78);
    nodesDS.add(placed);
    edgesDS.add(addEdges);
    expandedSections.add(secNodeId);
    nodesDS.update({
      id: secNodeId,
      label: sectionBaseLabel(title, list.length, true),
    });
    const fitKnowledge = () => {
      try {
        if (network && newIds.length > 1) {
          network.fit({
            nodes: newIds,
            animation: { duration: 220, easingFunction: "easeInOutQuad" },
          });
        }
      } catch (_) {
        scheduleFit();
      }
    };
    setTimeout(fitKnowledge, 140);
    setTimeout(fitKnowledge, 360);
  }

  if (expanded) scheduleFit();
  return true;
}

/** 收起某章：先收起其下各节的知识点，再删节节点与边 */
function collapseChapter(chNodeId) {
  if (!expandedChapters.has(chNodeId)) return;
  const secs = sectionsByChapter.get(chNodeId) || [];
  for (const sec of secs) {
    const sid = secNode(graphCourseId, sec.chapterId, sec.sectionId);
    collapseSectionKnowledge(sid);
    nodesDS.remove(sid);
    edgesDS.remove(edgeChToSec(chNodeId, sid));
  }
  expandedChapters.delete(chNodeId);
  const info = nodeInfoById.get(chNodeId);
  const title = info?.title || "章";
  nodesDS.update({
    id: chNodeId,
    label: chapterBaseLabel(title, secs.length, false),
  });
}

function toggleChapterSections(chNodeId) {
  if (!nodesDS || !edgesDS || graphCourseId == null) return;
  const secs = sectionsByChapter.get(chNodeId) || [];
  if (!secs.length) return;

  if (expandedChapters.has(chNodeId)) {
    collapseChapter(chNodeId);
    scheduleFit();
    return;
  }

  for (const oid of [...expandedChapters]) {
    if (oid !== chNodeId) collapseChapter(oid);
  }

  const addNodes = [];
  const addEdges = [];
  for (const sec of secs) {
    const id = secNode(graphCourseId, sec.chapterId, sec.sectionId);
    const knList = knowledgeBySection.get(id) || [];
    const cnt = knList.length;
    nodeInfoById.set(id, {
      title: sec.title,
      kind: "节",
      filePath: sec.filePath,
      chapterId: sec.chapterId,
      sectionId: sec.sectionId,
    });
    addNodes.push({
      id,
      label: sectionBaseLabel(sec.title, cnt, false),
      group: "section",
      shape: "box",
      margin: 26,
      font: { multi: true, size: 12, color: "#2d4a38" },
      widthConstraint: { maximum: 220 },
      color: {
        background: "#f1faf3",
        border: "#7eb89a",
        highlight: { background: "#e4f4e8", border: "#40916c" },
      },
      borderWidth: 2,
    });
    addEdges.push({
      id: edgeChToSec(chNodeId, id),
      from: chNodeId,
      to: id,
      arrows: "to",
    });
  }
  const placedSecs = placeNodesRightOfParent(chNodeId, addNodes, 320, 92);
  nodesDS.add(placedSecs);
  edgesDS.add(addEdges);
  expandedChapters.add(chNodeId);

  const chInfo = nodeInfoById.get(chNodeId);
  nodesDS.update({
    id: chNodeId,
    label: chapterBaseLabel(chInfo?.title || "章", secs.length, true),
  });
  setTimeout(() => scheduleFit(), 340);
}

function scheduleFit() {
  setTimeout(() => {
    try {
      network.fit({ animation: { duration: 200, easingFunction: "easeInOutQuad" } });
    } catch (_) {
      try {
        network.fit();
      } catch (_) {}
    }
  }, 50);
}

async function loadCourses() {
  const sel = $("courseSelect");
  sel.innerHTML = '<option value="">— 选择课程 —</option>';
  const list = await apiGet("/teacher/courses/list");
  for (const row of list || []) {
    const o = document.createElement("option");
    o.value = String(row.courseId);
    o.textContent = `${row.courseId} · ${trunc(row.courseName, 40)}`;
    sel.appendChild(o);
  }
}

async function buildGraph(courseId) {
  graphCourseId = courseId;
  knowledgeByNode.clear();
  nodeInfoById.clear();
  knowledgeBySection.clear();
  sectionsByChapter.clear();
  expandedSections.clear();
  expandedChapters.clear();

  const [details, chapters, sections, knowledge] = await Promise.all([
    apiGet(`/teacher/courses/${courseId}/details`),
    apiGet(`/stu/courses/${courseId}/outline/chapters`),
    apiGet(`/stu/courses/${courseId}/outline/sections`),
    apiGet(`/stu/courses/${courseId}/outline/knowledge`),
  ]);

  console.log("API返回数据:");
  console.log("details:", details);
  console.log("chapters:", chapters);
  console.log("sections:", sections);
  console.log("knowledge:", knowledge);

  chaptersData = chapters || [];

  const cidNum = Number(courseId);
  console.log("cidNum:", cidNum);

  for (const kn of knowledge || []) {
    const ch = Number(kn.chapterId);
    const se = Number(kn.sectionId);
    if (Number.isNaN(ch) || Number.isNaN(se)) continue;
    const sid = secNode(cidNum, ch, se);
    if (!knowledgeBySection.has(sid)) knowledgeBySection.set(sid, []);
    knowledgeBySection.get(sid).push(kn);
  }

  for (const sec of sections || []) {
    const chId = chNode(cidNum, sec.chapterId);
    console.log("处理section，chId:", chId, "sec:", sec);
    if (!sectionsByChapter.has(chId)) sectionsByChapter.set(chId, []);
    sectionsByChapter.get(chId).push(sec);
  }

  console.log("sectionsByChapter:", sectionsByChapter);

  const nodes = [];
  const edges = [];

  const rootId = cidNode(courseId);
  const rootLabel = trunc(details.courseName || `课程 ${courseId}`, 24);
  nodeInfoById.set(rootId, { title: rootLabel, kind: "课程" });
  nodes.push({
    id: rootId,
    label: rootLabel,
    group: "course",
    font: { multi: false, size: 14, color: "#f4fcf6" },
    margin: 30,
    shape: "box",
    widthConstraint: { maximum: 220 },
    color: {
      background: "#1b4332",
      border: "#0d2818",
      highlight: { background: "#2d6a4f", border: "#1b4332" },
    },
    borderWidth: 2,
  });

  console.log("准备添加chapters，数量:", (chapters || []).length);
  for (const ch of chapters || []) {
    const id = chNode(courseId, ch.chapterId);
    console.log("添加chapter节点:", id, ch);
    const nSec = (sectionsByChapter.get(id) || []).length;
    nodeInfoById.set(id, {
      title: ch.title,
      kind: "章",
      sort: ch.sortOrder,
      courseId,
      chapterId: ch.chapterId,
    });
    nodes.push({
      id,
      label: chapterBaseLabel(ch.title, nSec, false),
      group: "chapter",
      shape: "box",
      margin: 30,
      font: { multi: true, size: 13, color: "#1a3d2e" },
      widthConstraint: { maximum: 220 },
      color: {
        background: "#e8f5ec",
        border: "#52b788",
        highlight: { background: "#d8f0e0", border: "#2d6a4f" },
      },
      borderWidth: 2,
    });
    edges.push({ from: rootId, to: id, arrows: "to" });
  }

  console.log("最终nodes数组:", nodes);
  console.log("最终edges数组:", edges);

  nodesDS = new vis.DataSet(nodes);
  edgesDS = new vis.DataSet(edges);

  const opts = {
    layout: {
      hierarchical: { ...HIER_LAYOUT_OPTS },
    },
    physics: { enabled: false },
    interaction: { ...GRAPH_INTERACTION_STATIC },
    edges: {
      smooth: {
        enabled: true,
        type: "continuous",
        roundness: 0.55,
      },
      color: {
        color: "#6b9e7d",
        highlight: "#2d6a4f",
        opacity: 0.9,
      },
      width: 2,
    },
    nodes: {
      font: {
        size: 12,
        face: "system-ui, -apple-system, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif",
      },
    },
  };

  const container = $("graph");
  if (network) {
    network.destroy();
    network = null;
  }
  clearSuppressClickAfterDrag();

  attachGraphWheelZoom(container);

  /* 外层再挡一层双击（canvas 上另有 stopImmediatePropagation） */
  if (!container.dataset.dblclickGuard) {
    container.dataset.dblclickGuard = "1";
    container.addEventListener(
      "dblclick",
      (e) => {
        e.preventDefault();
        e.stopPropagation();
      },
      true
    );
  }

  network = new vis.Network(container, { nodes: nodesDS, edges: edgesDS }, opts);

  const armCanvasGuards = () => attachVisCanvasBlockDoubleClick(container);
  armCanvasGuards();
  requestAnimationFrame(armCanvasGuards);
  setTimeout(armCanvasGuards, 50);
  setTimeout(armCanvasGuards, 200);
  setTimeout(() => {
    try {
      network.fit({ animation: { duration: 260, easingFunction: "easeInOutQuad" } });
    } catch (_) {
      network.fit();
    }
  }, 120);
  /* 初次排版完成后关闭层级约束，节点可任意方向拖拽 */
  setTimeout(() => {
    if (!network) return;
    network.setOptions({
      layout: { hierarchical: false },
      physics: { enabled: false },
    });
    const pv = _pendingRestoreView;
    const sel = $("courseSelect").value;
    const sess = readUiSession();
    if (
      pv &&
      sess &&
      String(sess.courseId) === String(sel) &&
      typeof pv.scale === "number" &&
      pv.position &&
      typeof pv.position.x === "number" &&
      typeof pv.position.y === "number"
    ) {
      try {
        network.moveTo({
          scale: Math.min(4, Math.max(0.05, pv.scale)),
          position: { x: pv.position.x, y: pv.position.y },
          animation: false,
        });
      } catch (_) {
        /* ignore */
      }
    }
    _pendingRestoreView = null;
    setTimeout(() => saveUiSession(), 80);
  }, 550);

  /* 拖拽节点松手后 vis 仍会触发 click，导致误展开章/节；松手后短窗内忽略同节点 click */
  /* 仅抑制「知识点」节点：章/节常需拖开排版，不应吞掉随后的展开/加载 click */
  network.on("dragEnd", (params) => {
    scheduleSaveUiSession();
    const id = params.nodes && params.nodes[0];
    if (id && String(id).startsWith("k-")) {
      armSuppressClickAfterDrag(id);
    }
  });

  network.on("click", (p) => {
    try {
      window.getSelection()?.removeAllRanges?.();
    } catch (_) {
      /* ignore */
    }
    if (!p.nodes.length) {
      clearSuppressClickAfterDrag();
      clearDetail();
      return;
    }
    const nid = p.nodes[0];
    const now = Date.now();
    if (_lastNodeClick.id === nid && now - _lastNodeClick.t < 220) return;
    _lastNodeClick = { id: nid, t: now };
    if (_suppressClickAfterDragNodeId === nid) {
      clearSuppressClickAfterDrag();
      return;
    }
    clearSuppressClickAfterDrag();

    if (nid.startsWith("c-")) {
      const info = nodeInfoById.get(nid);
      showDetail({
        title: info?.title || "课程",
        meta: info?.kind || "课程",
        body: "这是课程根节点（书名）。点击章/节可继续展开知识点。",
      });
      /* 根节点点击不应触发全图 fit，否则会产生"闪一下"的重排感 */
      return;
    }

    if (nid.startsWith("ch-")) {
      toggleChapterSections(nid);
      const info = nodeInfoById.get(nid);
      showDetail({
        title: info?.title || nid,
        meta: info?.kind || "章",
        body: expandedChapters.has(nid)
          ? "已展开本节列表；再点此节点可收起。同时只会展开一章（手风琴）。"
          : "章下列表已收起；点击本节点展开该章下的「节」。",
      });
      fitCanvasToOriginal({ delayMs: 120 });
      return;
    }

    if (nid.startsWith("s-")) {
      const knCount = (knowledgeBySection.get(nid) || []).length;
      toggleSectionKnowledge(nid);
      const info = nodeInfoById.get(nid);
      const cid = graphCourseId;
      const extra =
        info?.kind === "节" && info.filePath ? `\n${info.filePath}` : "";
      const knLine =
        knCount > 0
          ? `知识点：${knCount} 条（图上${expandedSections.has(nid) ? "已展开子节点" : "已收起子节点"}）`
          : "知识点：暂无入库数据（请对该课程执行 knowledge.json 同步或重新上传解析）";
      const expandNote = knCount
        ? expandedSections.has(nid)
          ? "再点本节点可收起子节点"
          : "再点本节点可展开子节点"
        : "";
      const metaBlock = [info?.kind || "节", extra, knLine, expandNote]
        .filter(Boolean)
        .join("\n");

      $("detailEmpty").style.display = "none";
      $("detailTitle").style.display = "block";
      $("detailMeta").style.display = "block";
      $("detailSliceHeading").style.display = "none";
      $("detailTitle").textContent = info?.title || nid;
      $("detailMeta").textContent = metaBlock;
      $("detailBody").style.display = "block";
      $("detailBody").classList.remove("markdown-body");
      $("detailBody").innerHTML =
        '<p class="muted-load">正在加载切片 Markdown…</p>';

      if (cid != null && info?.chapterId != null && info?.sectionId != null) {
        (async () => {
          try {
            const data = await apiGet(
              `/stu/courses/${cid}/outline/section-md?chapterId=${info.chapterId}&sectionId=${info.sectionId}`
            );
            showDetail({
              title: info?.title || nid,
              meta: metaBlock,
              bodyMarkdown: data?.markdown ?? "",
              showSliceHeading: true,
              sliceAssetCtx: {
                courseId: cid,
                chapterId: info.chapterId,
                sectionId: info.sectionId,
              },
            });
          } catch (e) {
            showDetail({
              title: info?.title || nid,
              meta: metaBlock,
              body: `切片加载失败：${e.message || e}`,
              showSliceHeading: false,
            });
          }
        })();
      } else {
        showDetail({
          title: info?.title || nid,
          meta: metaBlock,
          body: "无法请求切片（缺少 courseId / 章节 id）。",
          showSliceHeading: false,
        });
      }
      fitCanvasToOriginal({ delayMs: 120 });
      return;
    }

    if (nid.startsWith("k-")) {
      const k = knowledgeByNode.get(nid);
      if (k) {
        const summ = (k.content || "").trim();
        const metaMd = knowledgeMetaToMarkdown(k.meta, k.id);
        const extra = knowledgeDetailToMarkdown(k.detail);
        const blocks = [];
        if (metaMd) blocks.push(metaMd);
        if (summ) blocks.push(`## 摘要\n\n${summ}`);
        if (extra) blocks.push(extra);
        if (k.detail && typeof k.detail === "object")
          blocks.push(
            `## 完整 detail JSON\n\n\`\`\`json\n${JSON.stringify(k.detail, null, 2)}\n\`\`\``
          );
        const md =
          blocks.length > 0
            ? blocks.join("\n\n---\n\n")
            : "（无摘要与扩展信息；可用 POST /teacher/courses/{id}/sync-knowledge-json 从 knowledge.json 同步）";
        const metaOne = [];
        metaOne.push(`章 id ${k.chapterId} · 节 id ${k.sectionId} · 知识点 id ${k.id}`);
        if (k.meta?.chapterTitle) metaOne.push(k.meta.chapterTitle);
        if (k.meta?.sectionTitle) metaOne.push(k.meta.sectionTitle);
        showDetail({
          title: k.title,
          meta: metaOne.join("\n"),
          bodyMarkdown: md,
          showSliceHeading: false,
        });
      }
      fitCanvasToOriginal();
      return;
    }

    const info = nodeInfoById.get(nid);
    if (info) {
      showDetail({
        title: info.title,
        meta: info.kind,
        body: "",
      });
      fitCanvasToOriginal();
      return;
    }
    showDetail({ title: nid, meta: "", body: "" });
    fitCanvasToOriginal();
  });
}

async function refresh() {
  const courseId = $("courseSelect").value;
  clearDetail();
  if (!courseId) {
    if (network) {
      network.destroy();
      network = null;
    }
    clearSuppressClickAfterDrag();
    nodesDS = null;
    edgesDS = null;
    graphCourseId = null;
    try {
      sessionStorage.removeItem(UI_SESSION_KEY);
    } catch (_) {
      /* ignore */
    }
    $("graph").innerHTML =
      '<p class="graph-placeholder">请选择课程。布局为<strong>从左到右</strong>：先见 课程 → 各章（竖向排列）。点击<strong>章</strong>展开该章的「节」；再点击<strong>节</strong>展开知识点。同时只展开一章，避免一屏铺满。</p>';
    return;
  }
  $("graph").innerHTML = "";
  try {
    await buildGraph(Number(courseId));
    setTimeout(() => saveUiSession(), 650);
  } catch (e) {
    $("graph").innerHTML = `<p class="graph-error">${String(e.message || e)}</p>`;
  }
}

$("btnRefresh").addEventListener("click", () => refresh());
$("btnReloadList").addEventListener("click", () => loadCourses().catch((e) => alert(e.message || e)));
$("courseSelect").addEventListener("change", () => refresh());

const pdfFileInput = $("pdfFile");
if ($("btnPickPdf") && pdfFileInput) {
  $("btnPickPdf").addEventListener("click", () => pdfFileInput.click());
}
if (pdfFileInput) {
  pdfFileInput.addEventListener("change", () => {
    const f = pdfFileInput.files?.[0];
    setUploadStatus(f ? `已选择：${f.name}` : "", false);
  });
}
if ($("btnUploadBook")) {
  $("btnUploadBook").addEventListener("click", async () => {
    const file = pdfFileInput?.files?.[0];
    if (!file) {
      setUploadStatus("请先点击「选择 PDF」选取教材文件", true);
      return;
    }
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && file.type !== "application/pdf") {
      setUploadStatus("仅支持 PDF 格式（.pdf）", true);
      return;
    }
    let courseName = ($("newCourseName")?.value || "").trim();
    if (!courseName) {
      courseName = file.name.replace(/\\.pdf$/i, "").trim() || "新课程";
    }
    if (courseName.length > 200) courseName = courseName.slice(0, 200);

    const btnUp = $("btnUploadBook");
    const btnPick = $("btnPickPdf");
    btnUp.disabled = true;
    if (btnPick) btnPick.disabled = true;
    setUploadStatus("正在创建课程…", false);
    try {
      const rawId = await apiPostJson("/teacher/courses", {
        teacherId: 0,
        courseName,
        description: "",
        objectives: "",
        requirements: "",
        coverUrl: "",
      });
      const courseId = Number.parseInt(String(rawId), 10);
      if (!Number.isFinite(courseId) || courseId < 1) {
        throw new Error(`创建课程返回无效 id：${String(rawId)}`);
      }
      setUploadStatus("正在解析 PDF 并写入知识图谱（耗时可能较长，请勿关闭页面）…", false);
      await apiUploadPdf(courseId, file);
      setUploadStatus("已完成。已切换到新课程，可点击章/节浏览知识点。", false);
      pdfFileInput.value = "";
      await loadCourses();
      $("courseSelect").value = String(courseId);
      await refresh();
    } catch (e) {
      setUploadStatus(String(e.message || e), true);
    } finally {
      btnUp.disabled = false;
      if (btnPick) btnPick.disabled = false;
    }
  });
}

window.addEventListener("beforeunload", () => {
  saveUiSession();
});

let _saveUiDebounce = null;
function scheduleSaveUiSession() {
  if (_saveUiDebounce) clearTimeout(_saveUiDebounce);
  _saveUiDebounce = setTimeout(() => {
    _saveUiDebounce = null;
    saveUiSession();
  }, 400);
}

loadCourses()
  .then(() => {
    restoreUiSessionBeforeRefresh();
    // 如果没有选择任何课程，自动选择第一个课程并加载图谱！
    const sel = $("courseSelect");
    if (!sel.value && sel.options.length > 1) {
      sel.value = sel.options[1].value;
    }
    return refresh();
  })
  .catch((e) => {
    $("graph").innerHTML = `<p class="graph-error">无法加载课程列表：${e.message || e}</p>`;
  });
