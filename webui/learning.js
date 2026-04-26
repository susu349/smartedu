/* global fetch, marked, DOMPurify */

const $ = (id) => document.getElementById(id);

// 静态假数据
const MOCK_DATA = {
  learnerId: 1,
  courseId: 10,
  learningPath: {
    learnerId: 1,
    courseId: 10,
    path: [
      { knowledgeId: 1, title: "互联网的定义与特征", order: 1, estimatedTime: 15, isReady: true },
      { knowledgeId: 2, title: "互联网的译名与术语使用", order: 2, estimatedTime: 10, isReady: true },
      { knowledgeId: 3, title: "网络、互连网与互联网（因特网）的核心区别", order: 3, estimatedTime: 20, isReady: true },
      { knowledgeId: 4, title: "互联网的三级结构与多层次ISP结构", order: 4, estimatedTime: 15, isReady: false },
      { knowledgeId: 5, title: "互联网交换点（IXP）的作用与意义", order: 5, estimatedTime: 12, isReady: false }
    ],
    totalEstimatedTime: 72
  },
  recommendations: {
    learnerId: 1,
    recommendations: [
      {
        knowledgeId: 3,
        title: "网络、互连网与互联网（因特网）的核心区别",
        reason: "前置知识点掌握度较高，准备度充分",
        priority: 0.95,
        prerequisites: [1, 2]
      }
    ]
  },
  knowledgeDetail: {
    1: {
      title: "互联网的定义与特征",
      summary: "互联网是全球最大的计算机网络，它通过互连数量极大的各种计算机网络构成，其核心特征是连通性和共享。",
      conclusion: "互联网是一个全球性的、由众多网络互连而成的计算机网络，它使得用户能够便捷、经济地交换信息和共享资源。",
      conditions: ["网络是互连的", "覆盖范围是全球性的"],
      definitions: [
        "互联网：由数量极大的各种计算机网络互连起来的全球性网络。",
        "连通性：互联网使上网用户之间，不管相距多远，都可以非常便捷、非常经济地交换各种信息。",
        "共享：指资源共享，包括信息、软件、硬件共享。"
      ],
      explanation: [
        "互联网不是单一网络，而是网络的网络。",
        "连通性使得信息交换仿佛用户终端直接相连，成本低廉。",
        "资源共享意味着网络上的资源（如服务器上的文件）可以被众多用户方便地使用。"
      ],
      misconceptions: [
        "认为'互联网'和'互连网'是同一个概念（后者仅指局部互连的网络）。",
        "认为'国际互联网'是更准确的称呼（'国际'二字是多余的，因为互联网本就是全球性的）。"
      ],
      example: "使用微信与朋友聊天、在电商网站购物、从云盘下载文件，都体现了互联网的连通性和共享。",
      mastery: 0.85
    },
    2: {
      title: "互联网的译名与术语使用",
      summary: "Internet的中文译名主要有'因特网'（官方推荐）和'互联网'（流行最广），后者更能体现其网络互连的特征。",
      conclusion: "在中文教材和通信中，对于Internet，应优先使用'互联网'这一译名。",
      definitions: [
        "因特网：全国科学技术名词审定委员会推荐的Internet译名。",
        "互联网：目前流行最广、事实上的标准Internet译名，能体现网络互连特征。"
      ],
      mastery: 0.6
    },
    3: {
      title: "网络、互连网与互联网（因特网）的核心区别",
      summary: "理解这三个概念的区别对于学习计算机网络至关重要。",
      conclusion: "网络是基础，互连网是局部连接，互联网是全球最大的互连网络。",
      mastery: 0.3
    }
  },
  states: {
    1: { mastery: 0.85, completed: true },
    2: { mastery: 0.6, completed: false },
    3: { mastery: 0.3, completed: false },
    4: { mastery: 0.1, completed: false },
    5: { mastery: 0, completed: false }
  }
};

let currentKnowledgeId = null;

function getMasteryBadge(mastery) {
  const level = mastery >= 0.7 ? "high" : mastery >= 0.3 ? "medium" : "low";
  const label = mastery >= 0.7 ? "熟练掌握" : mastery >= 0.3 ? "基本掌握" : "初步了解";
  return `<span class="mastery-badge ${level}">${label} ${Math.round(mastery * 100)}%</span>`;
}

function renderLearningPath(path, currentId) {
  const container = $("learningPath");
  container.innerHTML = path.map(item => {
    const state = MOCK_DATA.states[item.knowledgeId] || { mastery: 0, completed: false };
    const isActive = item.knowledgeId === currentId;
    const isCompleted = state.mastery >= 0.7;
    const classes = ["path-item"];
    if (isActive) classes.push("active");
    if (isCompleted) classes.push("completed");

    return `
      <div class="${classes.join(" ")}" data-id="${item.knowledgeId}" onclick="selectKnowledge(${item.knowledgeId})">
        <span class="order">${isCompleted ? "✓" : item.order}</span>
        <span class="title">${item.title}</span>
        <div class="meta">预计 ${item.estimatedTime} 分钟 ${!item.isReady ? "🔒" : ""}</div>
      </div>
    `;
  }).join("");
}

function renderRecommendations(recommendations) {
  const area = $("recommendationArea");
  if (!recommendations || recommendations.length === 0) {
    area.innerHTML = "";
    return;
  }

  const rec = recommendations[0];
  area.innerHTML = `
    <div class="recommendation-card">
      <h4>📌 推荐学习</h4>
      <p><strong>${rec.title}</strong></p>
      <p style="color: #666; font-size: 14px; margin: 4px 0;">${rec.reason}</p>
      <button class="btn btn-primary" onclick="selectKnowledge(${rec.knowledgeId})">开始学习</button>
    </div>
  `;
}

function renderKnowledgeContent(detail, knowledgeId) {
  const area = $("contentArea");
  const state = MOCK_DATA.states[knowledgeId] || { mastery: 0 };

  let contentHtml = `
    <div class="content-header">
      <h2 class="content-title">${detail.title}</h2>
      <div class="mastery-display">
        ${getMasteryBadge(state.mastery)}
      </div>
    </div>
  `;

  if (detail.summary) {
    contentHtml += `
      <div class="knowledge-section">
        <h3>摘要</h3>
        <p>${detail.summary}</p>
      </div>
    `;
  }

  if (detail.conclusion) {
    contentHtml += `
      <div class="knowledge-section">
        <h3>结论</h3>
        <p>${detail.conclusion}</p>
      </div>
    `;
  }

  if (detail.definitions && detail.definitions.length > 0) {
    contentHtml += `
      <div class="knowledge-section">
        <h3>定义</h3>
        <ul>
          ${detail.definitions.map(d => `<li>${d}</li>`).join("")}
        </ul>
      </div>
    `;
  }

  if (detail.explanation && detail.explanation.length > 0) {
    contentHtml += `
      <div class="knowledge-section">
        <h3>讲解要点</h3>
        <ul>
          ${detail.explanation.map(e => `<li>${e}</li>`).join("")}
        </ul>
      </div>
    `;
  }

  if (detail.example) {
    contentHtml += `
      <div class="knowledge-section">
        <h3>例子</h3>
        <p>${detail.example}</p>
      </div>
    `;
  }

  contentHtml += `
    <div class="action-buttons">
      <button class="btn btn-secondary" onclick="markAsViewed(${knowledgeId})">标记已读</button>
      <button class="btn btn-primary" onclick="goToQuiz(${knowledgeId})">去自测</button>
      <button class="btn btn-success" onclick="markAsCompleted(${knowledgeId})">标记已掌握</button>
    </div>
  `;

  area.innerHTML = `<div class="knowledge-body">${contentHtml}</div>`;
}

function selectKnowledge(knowledgeId) {
  currentKnowledgeId = knowledgeId;
  const detail = MOCK_DATA.knowledgeDetail[knowledgeId];

  if (detail) {
    renderKnowledgeContent(detail, knowledgeId);
    renderLearningPath(MOCK_DATA.learningPath.path, knowledgeId);
  }
}

function markAsViewed(knowledgeId) {
  alert(`已记录知识点 ${knowledgeId} 的阅读事件`);
}

function goToQuiz(knowledgeId) {
  window.location.href = `/ui/quiz.html?knowledgeId=${knowledgeId}`;
}

function markAsCompleted(knowledgeId) {
  MOCK_DATA.states[knowledgeId] = { mastery: 0.8, completed: true };
  alert("已标记为已掌握！");
  renderLearningPath(MOCK_DATA.learningPath.path, knowledgeId);
  const detail = MOCK_DATA.knowledgeDetail[knowledgeId];
  if (detail) {
    renderKnowledgeContent(detail, knowledgeId);
  }
}

async function loadLearningData() {
  try {
    // 尝试从 API 加载
    const pathResp = await fetch(`/api/recommend/path/${MOCK_DATA.learnerId}/${MOCK_DATA.courseId}`);
    const pathResult = await pathResp.json();
    if (pathResult.code === 0 && pathResult.data) {
      renderLearningPath(pathResult.data.path, null);
      renderRecommendations(pathResult.data.path.slice(0, 1));
      return;
    }
  } catch (e) {
    console.log("API not available, using mock data");
  }

  // 使用静态假数据
  renderLearningPath(MOCK_DATA.learningPath.path, null);
  renderRecommendations(MOCK_DATA.recommendations.recommendations);
}

function init() {
  loadLearningData();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
