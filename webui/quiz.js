/* global fetch */

const $ = (id) => document.getElementById(id);

// 静态假数据
const MOCK_DATA = {
  learnerId: 1,
  quizzes: {
    1: {
      learnerId: 1,
      knowledgeId: 1,
      questions: [
        {
          id: "q1",
          type: "single_choice",
          question: "互联网的两个基本特点是什么？",
          options: [
            "连通性和共享",
            "速度和安全",
            "稳定和高效",
            "广泛和便捷"
          ],
          answer: "0",
          explanation: "互联网的核心特征是连通性（用户间便捷交换信息）和共享（资源共享）。"
        },
        {
          id: "q2",
          type: "true_false",
          question: "互连网和互联网是同一个概念。",
          answer: "false",
          explanation: "互连网指局部范围互连的网络，互联网特指覆盖全球的最大计算机网络。"
        },
        {
          id: "q3",
          type: "single_choice",
          question: "以下哪项体现了互联网的共享特征？",
          options: [
            "使用微信聊天",
            "从云盘下载文件",
            "浏览新闻网站",
            "发送电子邮件"
          ],
          answer: "1",
          explanation: "从云盘下载文件体现了资源共享，其他选项主要体现连通性。"
        }
      ]
    },
    2: {
      learnerId: 1,
      knowledgeId: 2,
      questions: [
        {
          id: "q1",
          type: "single_choice",
          question: "全国科学技术名词审定委员会推荐的 Internet 译名是什么？",
          options: ["互联网", "因特网", "网际网", "国际互联网"],
          answer: "1",
          explanation: "全国科学技术名词审定委员会推荐使用'因特网'作为 Internet 的中文译名。"
        },
        {
          id: "q2",
          type: "true_false",
          question: "'互联网'这一译名更能体现网络互连的特征。",
          answer: "true",
          explanation: "'互联网'字面上更能体现由多个网络互连而成的意思。"
        }
      ]
    },
    3: {
      learnerId: 1,
      knowledgeId: 3,
      questions: [
        {
          id: "q1",
          type: "single_choice",
          question: "覆盖范围最小的是？",
          options: ["网络", "互连网", "互联网", "因特网"],
          answer: "0",
          explanation: "网络是基础，可以是一个局部的网络；互连网是多个网络连接；互联网/因特网是全球最大的互连网络。"
        }
      ]
    }
  }
};

let currentQuiz = null;
let currentQuestionIndex = 0;
let answers = [];
let submitted = false;

function getOptionLabel(index) {
  return String.fromCharCode(65 + index); // A, B, C, D...
}

function renderQuiz(quiz) {
  currentQuiz = quiz;
  currentQuestionIndex = 0;
  answers = new Array(quiz.questions.length).fill(null);
  submitted = false;
  renderCurrentQuestion();
}

function renderCurrentQuestion() {
  const area = $("quizArea");
  const question = currentQuiz.questions[currentQuestionIndex];

  let optionsHtml = "";
  if (question.type === "single_choice" && question.options) {
    optionsHtml = `
      <ul class="options-list">
        ${question.options.map((opt, idx) => `
          <li class="option-item" data-index="${idx}" onclick="selectOption(${idx})">
            <span class="option-label">${getOptionLabel(idx)}.</span>
            ${opt}
          </li>
        `).join("")}
      </ul>
    `;
  } else if (question.type === "true_false") {
    optionsHtml = `
      <ul class="options-list">
        <li class="option-item" data-index="true" onclick="selectOption('true')">
          <span class="option-label">✓</span> 正确
        </li>
        <li class="option-item" data-index="false" onclick="selectOption('false')">
          <span class="option-label">✗</span> 错误
        </li>
      </ul>
    `;
  }

  let explanationHtml = "";
  if (submitted) {
    explanationHtml = `
      <div class="explanation">
        <h4>解析</h4>
        <p>${question.explanation}</p>
      </div>
    `;
  }

  area.innerHTML = `
    <div class="quiz-header">
      <h2 class="quiz-title">自测练习</h2>
      <div class="progress-info">
        第 ${currentQuestionIndex + 1} / ${currentQuiz.questions.length} 题
      </div>
    </div>
    <div class="question-card">
      <div class="question-text">${question.question}</div>
      ${optionsHtml}
      ${explanationHtml}
    </div>
    <div class="quiz-navigation">
      <button class="btn btn-secondary" id="prevBtn" ${currentQuestionIndex === 0 ? "disabled" : ""}>上一题</button>
      ${!submitted ? `
        <button class="btn btn-primary" id="submitBtn" ${answers[currentQuestionIndex] === null ? "disabled" : ""}>提交答案</button>
      ` : `
        <button class="btn btn-success" id="nextBtn" ${currentQuestionIndex >= currentQuiz.questions.length - 1 ? "disabled" : ""}>
          ${currentQuestionIndex >= currentQuiz.questions.length - 1 ? "查看结果" : "下一题"}
        </button>
      `}
    </div>
  `;

  // 更新选项状态
  if (answers[currentQuestionIndex] !== null) {
    const selectedIndex = answers[currentQuestionIndex];
    document.querySelectorAll(".option-item").forEach(item => {
      const idx = item.dataset.index;
      if (idx === String(selectedIndex) || (idx === "true" && selectedIndex === true) || (idx === "false" && selectedIndex === false)) {
        item.classList.add("selected");
      }
      if (submitted) {
        const correctAnswer = question.answer;
        if (idx === correctAnswer || (idx === "true" && correctAnswer === "true") || (idx === "false" && correctAnswer === "false")) {
          item.classList.add("correct");
        } else if (item.classList.contains("selected") && idx !== correctAnswer) {
          item.classList.add("wrong");
        }
      }
    });
  }

  // 绑定按钮事件
  if ($("prevBtn")) $("prevBtn").onclick = goToPrev;
  if ($("submitBtn")) $("submitBtn").onclick = submitAnswer;
  if ($("nextBtn")) $("nextBtn").onclick = goToNextOrResults;
}

function selectOption(index) {
  if (submitted) return;
  answers[currentQuestionIndex] = index;
  renderCurrentQuestion();
}

function submitAnswer() {
  submitted = true;
  renderCurrentQuestion();
}

function goToPrev() {
  if (currentQuestionIndex > 0) {
    currentQuestionIndex--;
    submitted = false;
    renderCurrentQuestion();
  }
}

function goToNextOrResults() {
  if (currentQuestionIndex < currentQuiz.questions.length - 1) {
    currentQuestionIndex++;
    submitted = false;
    renderCurrentQuestion();
  } else {
    renderResults();
  }
}

function renderResults() {
  const area = $("quizArea");
  let correctCount = 0;

  currentQuiz.questions.forEach((q, idx) => {
    if (String(answers[idx]) === String(q.answer)) {
      correctCount++;
    }
  });

  const score = correctCount / currentQuiz.questions.length;
  const scoreClass = score >= 0.8 ? "score-high" : score >= 0.6 ? "score-medium" : "score-low";

  area.innerHTML = `
    <div class="results-card">
      <h2>答题完成！</h2>
      <div class="score-display ${scoreClass}">
        ${Math.round(score * 100)}%
      </div>
      <p>共 ${currentQuiz.questions.length} 题，答对 ${correctCount} 题</p>
      <div style="margin-top: 30px;">
        <button class="btn btn-secondary" onclick="restartQuiz()">重新答题</button>
        <button class="btn btn-primary" onclick="window.location.href='/ui/learning.html'">返回学习</button>
      </div>
    </div>
  `;
}

function restartQuiz() {
  renderQuiz(currentQuiz);
}

async function loadQuiz(knowledgeId) {
  try {
    const response = await fetch(`/api/recommend/quiz?learner_id=${MOCK_DATA.learnerId}&knowledge_id=${knowledgeId}`);
    const result = await response.json();
    if (result.code === 0 && result.data && result.data.questions.length > 0) {
      renderQuiz(result.data);
      return;
    }
  } catch (e) {
    console.log("API not available, using mock data");
  }

  const quiz = MOCK_DATA.quizzes[knowledgeId];
  if (quiz) {
    renderQuiz(quiz);
  }
}

function init() {
  $("loadQuizBtn").onclick = () => {
    const knowledgeId = parseInt($("knowledgeSelect").value);
    loadQuiz(knowledgeId);
  };

  // 检查 URL 参数
  const params = new URLSearchParams(window.location.search);
  const knowledgeId = params.get("knowledgeId");
  if (knowledgeId) {
    $("knowledgeSelect").value = knowledgeId;
    loadQuiz(parseInt(knowledgeId));
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
