/* global vis */

const $ = (id) => document.getElementById(id);

let network = null;
let currentCourseId = null;
let knowledgeDetailCache = {};

// 颜色配置
const COLORS = {
    mastered: { background: '#dcfce7', border: '#22c55e' },
    learning: { background: '#fef3c7', border: '#f59e0b' },
    new: { background: '#f1f5f9', border: '#94a3b8' },
    hover: { background: '#dbeafe', border: '#2563eb' }
};

async function loadCourses() {
    try {
        const resp = await fetch('/teacher/courses/list');
        const data = await resp.json();
        if (data.code === 0 && data.data) {
            const select = $('course-select');
            select.innerHTML = '<option value="">选择课程</option>';
            data.data.forEach(course => {
                const opt = document.createElement('option');
                opt.value = course.courseId;
                opt.textContent = `${course.courseId} - ${course.courseName}`;
                select.appendChild(opt);
            });
            // 默认选择课程10
            if (data.data.some(c => c.courseId === 10)) {
                select.value = '10';
            }
        }
    } catch (e) {
        console.error('Failed to load courses', e);
    }
}

async function loadKnowledgeData(courseId) {
    // 先尝试从API加载知识点详情
    try {
        const resp = await fetch(`/teacher/courses/${courseId}/outline/knowledge`);
        const data = await resp.json();
        if (data.code === 0 && data.data) {
            data.data.forEach(k => {
                knowledgeDetailCache[k.id] = k;
            });
        }
    } catch (e) {
        console.error('Failed to load knowledge detail', e);
    }
}

async function loadProgress(courseId) {
    // 用学习者1的进度
    try {
        const resp = await fetch(`/api/learner/1/progress?course_id=${courseId}`);
        const data = await resp.json();
        if (data.code === 0 && data.data) {
            const states = {};
            data.data.states.forEach(s => {
                states[s.knowledgeId] = s;
            });
            return { states, ...data.data };
        }
    } catch (e) {
        console.error('Failed to load progress', e);
    }
    return null;
}

function getNodeColor(mastery) {
    if (mastery >= 0.7) return COLORS.mastered;
    if (mastery >= 0.3) return COLORS.learning;
    return COLORS.new;
}

async function loadGraph(courseId) {
    if (!courseId) return;

    currentCourseId = courseId;

    // 加载知识点详情
    await loadKnowledgeData(courseId);

    // 加载学习进度
    const progress = await loadProgress(courseId);
    const states = progress?.states || {};

    // 加载图谱数据
    try {
        const resp = await fetch(`/api/graph/${courseId}`);
        const data = await resp.json();
        if (data.code !== 0 || !data.data) {
            alert('加载图谱失败');
            return;
        }

        const graphData = data.data;

        // 准备节点
        const nodes = graphData.nodes.map(n => {
            const state = states[n.id];
            const mastery = state?.mastery || 0;
            const color = getNodeColor(mastery);

            return {
                id: n.id,
                label: n.label,
                title: `掌握度: ${Math.round(mastery * 100)}%`,
                color,
                font: { size: 13 },
                shape: 'box',
                margin: 12
            };
        });

        // 准备边
        const edges = graphData.edges.map((e, idx) => ({
            id: idx,
            from: e.from,
            to: e.to,
            label: e.relationship === 'prerequisite' ? '前置' : '',
            arrows: 'to',
            color: { color: '#94a3b8', highlight: '#2563eb' },
            smooth: { type: 'continuous' }
        }));

        // 创建网络
        const container = $('graph-container');
        const visData = { nodes: new vis.DataSet(nodes), edges: new vis.DataSet(edges) };
        const options = {
            layout: {
                hierarchical: {
                    enabled: true,
                    direction: 'LR',
                    nodeSpacing: 150,
                    treeSpacing: 200
                }
            },
            physics: { enabled: false },
            interaction: {
                hover: true,
                hoverConnectedEdges: true,
                tooltipDelay: 200
            },
            nodes: { shape: 'box' }
        };

        if (network) {
            network.destroy();
        }

        network = new vis.Network(container, visData, options);

        // 点击事件
        network.on('click', (params) => {
            if (params.nodes.length > 0) {
                const nodeId = params.nodes[0];
                showNodeDetail(nodeId, states[nodeId]);
            }
        });

        // 更新进度显示
        updateProgressDisplay(progress);

    } catch (e) {
        console.error('Failed to load graph', e);
        alert('加载图谱失败');
    }
}

function showNodeDetail(nodeId, state) {
    const detail = knowledgeDetailCache[nodeId];
    const sidebar = $('detail-area');

    if (!detail) {
        sidebar.innerHTML = `
            <div id="detail-title">知识点 #${nodeId}</div>
            <div id="detail-content">暂无详情数据</div>
        `;
        return;
    }

    const mastery = state?.mastery || 0;
    const masteryLabel = mastery >= 0.7 ? '已掌握' : mastery >= 0.3 ? '学习中' : '未开始';

    let html = `<div id="detail-title">${escapeHtml(detail.title)}</div>`;
    html += `<p><strong>状态:</strong> <span style="padding: 3px 8px; border-radius: 4px; color: white; background: ${mastery >= 0.7 ? '#22c55e' : mastery >= 0.3 ? '#f59e0b' : '#94a3b8'}">${masteryLabel} (${Math.round(mastery * 100)}%)</span></p>`;

    if (detail.content) {
        html += `<p><strong>摘要:</strong> ${escapeHtml(detail.content)}</p>`;
    }

    if (detail.detail?.conclusion) {
        html += `<p><strong>结论:</strong> ${escapeHtml(detail.detail.conclusion)}</p>`;
    }

    sidebar.innerHTML = html;

    // 记录查看事件
    recordViewEvent(nodeId);
}

async function recordViewEvent(knowledgeId) {
    try {
        await fetch('/api/learning/event', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                learnerId: 1,
                eventType: 'view',
                knowledgeId
            })
        });
    } catch (e) {
        console.error('Failed to record event', e);
    }
}

function updateProgressDisplay(progress) {
    const el = $('progress-text');
    if (!progress) {
        el.textContent = '暂无进度数据';
        return;
    }
    el.innerHTML = `
        总知识点: ${progress.totalKnowledge}<br>
        已掌握: ${progress.completedCount}<br>
        学习中: ${progress.inProgressCount}<br>
        平均掌握度: ${Math.round(progress.avgMastery * 100)}%
    `;
}

function escapeHtml(s) {
    if (!s) return '';
    return s.replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[m]));
}

async function init() {
    await loadCourses();

    $('load-btn').onclick = () => {
        const courseId = $('course-select').value;
        if (courseId) {
            loadGraph(courseId);
        }
    };

    // 自动加载课程10
    const select = $('course-select');
    if (select.value === '10') {
        loadGraph('10');
    } else if (select.options.length > 1) {
        select.value = '10';
        loadGraph('10');
    }
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
} else {
    init();
}
