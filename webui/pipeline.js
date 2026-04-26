// SmartEdu 流水线页面 JS - 新版支持实时进度

const state = {
  selectedFile: null,
  taskId: null,
  pollInterval: null,
  isRunning: false,
};

// DOM 元素
const elements = {
  uploadArea: document.getElementById('uploadArea'),
  pdfFileInput: document.getElementById('pdfFileInput'),
  courseSelect: document.getElementById('courseSelect'),
  courseName: document.getElementById('courseName'),
  startBtn: document.getElementById('startBtn'),
  uploadText: document.getElementById('uploadText'),
  progressContainer: document.getElementById('progressContainer'),
  logContainer: document.getElementById('logContainer'),
  logContent: document.getElementById('logContent'),
  clearLogBtn: document.getElementById('clearLogBtn'),
  progressTitle: document.getElementById('progressTitle'),
  progressPercent: document.getElementById('progressPercent'),
  progressFill: document.getElementById('progressFill'),
  resultContainer: document.getElementById('resultContainer'),
  statChapters: document.getElementById('statChapters'),
  statSections: document.getElementById('statSections'),
  statKnowledge: document.getElementById('statKnowledge'),
  viewGraphBtn: document.getElementById('viewGraphBtn'),
  goLearnBtn: document.getElementById('goLearnBtn'),
  resetBtn: document.getElementById('resetBtn'),
};

// 阶段映射到步骤
const stageToStep = {
  'uploading': { step: 'upload', weight: 0.1 },
  'ocr': { step: 'ocr', weight: 0.25 },
  'title': { step: 'ocr', weight: 0.30 },
  'locate': { step: 'ocr', weight: 0.35 },
  'chunk': { step: 'ocr', weight: 0.40 },
  'insertion': { step: 'ocr', weight: 0.45 },
  'manifest': { step: 'ocr', weight: 0.50 },
  'knowledge': { step: 'knowledge', weight: 0.75 },
  'quiz': { step: 'knowledge', weight: 0.85 },
  'database': { step: 'database', weight: 0.95 },
  'done': { step: 'database', weight: 1.0 },
};

// 日志函数
function addLog(message, type = 'info') {
  const line = document.createElement('div');
  line.className = `log-line ${type}`;
  line.textContent = message;
  elements.logContent.appendChild(line);
  elements.logContent.scrollTop = elements.logContent.scrollHeight;
}

function clearLog() {
  elements.logContent.innerHTML = '';
}

// 更新步骤状态
function updateStep(stepName, status) {
  const stepEl = document.getElementById(`step-${stepName}`);
  const statusEl = document.getElementById(`status-${stepName}`);

  if (!stepEl || !statusEl) return;

  ['pending', 'running', 'completed', 'error'].forEach(c => stepEl.classList.remove(c));

  let statusText = '';
  switch (status) {
    case 'pending': statusText = '等待中'; break;
    case 'running': statusText = '处理中...'; break;
    case 'completed': statusText = '✓ 完成'; break;
    case 'error': statusText = '✗ 失败'; break;
  }

  stepEl.classList.add(status);
  statusEl.textContent = statusText;
  statusEl.className = `step-status ${status}`;
}

// 更新进度条
function updateProgress(progress, title = '处理中...') {
  elements.progressTitle.textContent = title;
  const percent = Math.round(progress * 100);
  elements.progressPercent.textContent = `${percent}%`;
  elements.progressFill.style.width = `${percent}%`;
}

// 从阶段更新所有步骤状态
function updateStepsFromStage(stage) {
  // 重置所有步骤
  const allSteps = ['upload', 'ocr', 'knowledge', 'database'];

  // 找到当前阶段的索引
  const stageOrder = ['uploading', 'ocr', 'title', 'locate', 'chunk', 'insertion', 'manifest', 'knowledge', 'quiz', 'database', 'done'];
  const currentStageIndex = stageOrder.indexOf(stage);

  allSteps.forEach((stepName, idx) => {
    // 确定这个步骤的关键阶段
    let stepStartStage, stepCompleteStage;
    if (stepName === 'upload') {
      stepStartStage = 'uploading';
      stepCompleteStage = 'uploading';
    } else if (stepName === 'ocr') {
      stepStartStage = 'ocr';
      stepCompleteStage = 'manifest';
    } else if (stepName === 'knowledge') {
      stepStartStage = 'knowledge';
      stepCompleteStage = 'knowledge';
    } else if (stepName === 'database') {
      stepStartStage = 'database';
      stepCompleteStage = 'done';
    }

    const startIdx = stageOrder.indexOf(stepStartStage);
    const completeIdx = stageOrder.indexOf(stepCompleteStage);

    if (currentStageIndex < startIdx) {
      updateStep(stepName, 'pending');
    } else if (currentStageIndex >= startIdx && currentStageIndex <= completeIdx) {
      updateStep(stepName, 'running');
    } else {
      updateStep(stepName, 'completed');
    }
  });
}

// 加载课程列表
async function loadCourses() {
  try {
    const resp = await fetch('/teacher/courses/list');
    const data = await resp.json();
    if (data.code === 0 && data.data) {
      elements.courseSelect.innerHTML = '<option value="">— 选择已有课程（可选）—</option>';
      data.data.forEach(course => {
        const option = document.createElement('option');
        option.value = course.course_id;
        option.textContent = `${course.course_id} · ${course.course_name}`;
        elements.courseSelect.appendChild(option);
      });
    }
  } catch (e) {
    console.error('加载课程列表失败', e);
  }
}

// 重置所有状态
function resetUI() {
  state.selectedFile = null;
  state.taskId = null;
  state.isRunning = false;
  if (state.pollInterval) {
    clearInterval(state.pollInterval);
    state.pollInterval = null;
  }

  // 清空
  clearLog();
  elements.progressContainer.style.display = 'none';
  elements.logContainer.style.display = 'none';
  elements.resultContainer.classList.remove('show');
  elements.uploadArea.classList.remove('disabled');
  elements.uploadText.textContent = '点击或将 PDF 拖到这里上传';

  // 重置步骤
  ['upload', 'ocr', 'knowledge', 'database'].forEach(step => updateStep(step, 'pending'));
  updateProgress(0, '准备中...');

  // 重置按钮
  elements.startBtn.disabled = true;
  elements.startBtn.textContent = '开始处理';
}

// 上传区域事件
elements.uploadArea.addEventListener('click', (e) => {
  if (e.target === elements.startBtn || e.target === elements.courseSelect || e.target === elements.courseName) return;
  if (!state.isRunning) {
    elements.pdfFileInput.click();
  }
});

elements.uploadArea.addEventListener('dragover', (e) => {
  e.preventDefault();
  if (!state.isRunning) {
    elements.uploadArea.classList.add('dragover');
  }
});

elements.uploadArea.addEventListener('dragleave', () => {
  elements.uploadArea.classList.remove('dragover');
});

elements.uploadArea.addEventListener('drop', (e) => {
  e.preventDefault();
  elements.uploadArea.classList.remove('dragover');
  if (!state.isRunning && e.dataTransfer.files.length) {
    const file = e.dataTransfer.files[0];
    if (file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')) {
      selectFile(file);
    } else {
      addLog('请上传 PDF 文件！', 'error');
    }
  }
});

elements.pdfFileInput.addEventListener('change', (e) => {
  if (e.target.files.length) {
    selectFile(e.target.files[0]);
  }
});

function selectFile(file) {
  state.selectedFile = file;
  elements.uploadText.textContent = `已选择: ${file.name} (${formatFileSize(file.size)})`;
  elements.startBtn.disabled = false;
  addLog(`已选择文件: ${file.name}`, 'info');
}

function formatFileSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / 1024 / 1024).toFixed(1) + ' MB';
}

// 开始按钮
elements.startBtn.addEventListener('click', async () => {
  if (!state.selectedFile) {
    addLog('请先选择 PDF 文件！', 'warning');
    return;
  }

  if (state.isRunning) {
    return;
  }

  state.isRunning = true;
  elements.uploadArea.classList.add('disabled');
  elements.startBtn.disabled = true;
  elements.startBtn.textContent = '⏳ 处理中...';
  elements.progressContainer.style.display = 'block';
  elements.logContainer.style.display = 'block';

  addLog('开始上传...', 'info');

  try {
    const formData = new FormData();
    formData.append('file', state.selectedFile);

    const url = new URL('/api/v1/pipeline/run-all', window.location.origin);

    // 处理课程 ID 或课程名称
    const selectedCourseId = elements.courseSelect.value;
    const newCourseName = elements.courseName.value.trim();

    if (selectedCourseId) {
      url.searchParams.set('course_id', selectedCourseId);
    } else if (newCourseName) {
      url.searchParams.set('course_name', newCourseName);
    }

    const response = await fetch(url.toString(), {
      method: 'POST',
      body: formData,
    });

    const data = await response.json();

    if (data.code !== 0) {
      throw new Error(data.message || '启动失败');
    }

    state.taskId = data.data.task_id;
    addLog(`任务已启动: ${state.taskId}`, 'success');

    // 开始轮询状态
    startPolling();

  } catch (err) {
    console.error(err);
    addLog(`错误: ${err.message}`, 'error');
    updateStep('upload', 'error');
    state.isRunning = false;
    elements.startBtn.disabled = false;
    elements.startBtn.textContent = '🚀 重试';
  }
});

// 轮询状态
function startPolling() {
  if (state.pollInterval) {
    clearInterval(state.pollInterval);
  }

  state.pollInterval = setInterval(pollStatus, 1500);
  pollStatus(); // 立即查询一次
}

async function pollStatus() {
  if (!state.taskId) return;

  try {
    const response = await fetch(`/api/v1/pipeline/status/${state.taskId}`);
    const data = await response.json();

    if (data.code !== 0) {
      throw new Error(data.message || '查询失败');
    }

    const task = data.data;

    // 更新日志（新增的）
    const currentLogs = elements.logContent.querySelectorAll('.log-line').length;
    if (task.logs && task.logs.length > currentLogs) {
      for (let i = currentLogs; i < task.logs.length; i++) {
        const logMsg = task.logs[i];
        // 简单判断日志类型
        let type = 'info';
        if (logMsg.includes('错误') || logMsg.includes('失败')) type = 'error';
        else if (logMsg.includes('完成') || logMsg.includes('成功')) type = 'success';
        else if (logMsg.includes('警告')) type = 'warning';
        addLog(logMsg, type);
      }
    }

    // 更新进度
    updateProgress(task.progress, task.message || '处理中...');

    // 更新步骤
    updateStepsFromStage(task.stage);

    // 检查任务状态
    if (task.status === 'completed') {
      clearInterval(state.pollInterval);
      state.pollInterval = null;
      state.isRunning = false;

      // 更新步骤为完成
      ['upload', 'ocr', 'knowledge', 'database'].forEach(step => updateStep(step, 'completed'));
      updateProgress(1, '完成！');
      addLog('流水线处理完成！', 'success');

      // 显示结果
      showResults(task.result);
    } else if (task.status === 'failed') {
      clearInterval(state.pollInterval);
      state.pollInterval = null;
      state.isRunning = false;

      // 找到失败的步骤并标记为错误
      const failedStep = stageToStep[task.stage]?.step || 'database';
      updateStep(failedStep, 'error');

      addLog(`任务失败: ${task.error}`, 'error');
      elements.startBtn.disabled = false;
      elements.startBtn.textContent = '🚀 重试';
      elements.uploadArea.classList.remove('disabled');
    }

  } catch (err) {
    console.error('查询状态失败', err);
  }
}

// 显示结果
function showResults(result) {
  if (!result) {
    result = { chapters_count: 0, sections_count: 0, knowledge_count: 0 };
  }
  elements.statChapters.textContent = result.chapters_count || 0;
  elements.statSections.textContent = result.sections_count || 0;
  elements.statKnowledge.textContent = result.knowledge_count || 0;
  elements.resultContainer.classList.add('show');

  // 保存 course_id 供跳转使用
  if (result.course_id) {
    elements.viewGraphBtn.dataset.courseId = result.course_id;
  }
}

// 结果按钮
elements.viewGraphBtn.addEventListener('click', () => {
  // 跳转到知识图谱
  window.location.href = '/ui/index.html';
});

elements.goLearnBtn.addEventListener('click', () => {
  window.location.href = '/ui/learning.html';
});

elements.resetBtn.addEventListener('click', () => {
  resetUI();
});

elements.clearLogBtn.addEventListener('click', clearLog);

// 初始化
resetUI();
loadCourses();
addLog('欢迎使用 SmartEdu 流水线！请上传 PDF 开始。', 'info');
