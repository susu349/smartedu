/* global fetch */

const $ = (id) => document.getElementById(id);

// 静态假数据
const MOCK_DATA = {
  learnerId: 1,
  courseId: 10,
  progress: {
    learnerId: 1,
    courseId: 10,
    totalKnowledge: 152,
    completedCount: 23,
    inProgressCount: 15,
    avgMastery: 0.35,
    states: [
      {
        knowledgeId: 1,
        title: "互联网的定义与特征",
        mastery: 0.85,
        viewCount: 5,
        correctCount: 3,
        wrongCount: 0,
        lastViewAt: "2026-04-25T10:30:00"
      },
      {
        knowledgeId: 2,
        title: "互联网的译名与术语使用",
        mastery: 0.6,
        viewCount: 3,
        correctCount: 1,
        wrongCount: 1,
        lastViewAt: "2026-04-24T15:00:00"
      },
      {
        knowledgeId: 3,
        title: "网络、互连网与互联网（因特网）的核心区别",
        mastery: 0.3,
        viewCount: 2,
        correctCount: 0,
        wrongCount: 0,
        lastViewAt: "2026-04-23T09:00:00"
      },
      {
        knowledgeId: 4,
        title: "互联网的三级结构与多层次ISP结构",
        mastery: 0.1,
        viewCount: 1,
        correctCount: 0,
        wrongCount: 0,
        lastViewAt: "2026-04-22T14:00:00"
      },
      {
        knowledgeId: 5,
        title: "互联网交换点（IXP）的作用与意义",
        mastery: 0,
        viewCount: 0,
        correctCount: 0,
        wrongCount: 0,
        lastViewAt: null
      }
    ]
  }
};

function getMasteryClass(mastery) {
  if (mastery >= 0.7) return "mastery-high";
  if (mastery >= 0.3) return "mastery-medium";
  return "mastery-low";
}

function renderKnowledgeList(states) {
  const list = $("knowledgeList");
  list.innerHTML = states.map(state => `
    <div class="knowledge-item">
      <div class="knowledge-title">${state.title}</div>
      <div class="mastery-indicator">
        <div class="mastery-fill ${getMasteryClass(state.mastery)}" style="width: ${state.mastery * 100}%"></div>
      </div>
      <div class="mastery-text">${Math.round(state.mastery * 100)}%</div>
    </div>
  `).join("");
}

function updateDashboard(progress) {
  $("totalKnowledge").textContent = progress.totalKnowledge;
  $("completedCount").textContent = progress.completedCount;
  $("inProgressCount").textContent = progress.inProgressCount;
  $("avgMastery").textContent = `${Math.round(progress.avgMastery * 100)}%`;
  $("avgMasteryBar").style.width = `${progress.avgMastery * 100}%`;

  renderKnowledgeList(progress.states);
}

async function loadProgress() {
  const courseId = parseInt($("courseSelect").value);

  try {
    // 尝试从 API 加载
    const response = await fetch(`/api/learner/${MOCK_DATA.learnerId}/progress?course_id=${courseId}`);
    const result = await response.json();
    if (result.code === 0 && result.data) {
      updateDashboard(result.data);
      return;
    }
  } catch (e) {
    console.log("API not available, using mock data");
  }

  // 使用静态假数据
  const mockProgress = { ...MOCK_DATA.progress, courseId };
  updateDashboard(mockProgress);
}

function init() {
  $("courseSelect").addEventListener("change", loadProgress);
  loadProgress();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
