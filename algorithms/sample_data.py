"""
示例数据 - 计算机网络知识点
"""

from algorithms.recommendation import KnowledgeNode

# 计算机网络示例知识点
SAMPLE_KNOWLEDGE_NODES = [
    KnowledgeNode(
        knowledge_id=1,
        title="互联网的定义与特征",
        difficulty=0.3,
        importance=0.9,
        prerequisites=[]
    ),
    KnowledgeNode(
        knowledge_id=2,
        title="互联网的译名与术语使用",
        difficulty=0.2,
        importance=0.5,
        prerequisites=[]
    ),
    KnowledgeNode(
        knowledge_id=3,
        title="网络、互连网与互联网（因特网）的核心区别",
        difficulty=0.4,
        importance=0.8,
        prerequisites=[1, 2]
    ),
    KnowledgeNode(
        knowledge_id=4,
        title="互联网的三级结构与多层次ISP结构",
        difficulty=0.5,
        importance=0.7,
        prerequisites=[1, 3]
    ),
    KnowledgeNode(
        knowledge_id=5,
        title="互联网交换点（IXP）的作用与意义",
        difficulty=0.5,
        importance=0.6,
        prerequisites=[4]
    ),
    KnowledgeNode(
        knowledge_id=6,
        title="互联网的组成：边缘部分与核心部分",
        difficulty=0.4,
        importance=0.8,
        prerequisites=[1, 3]
    ),
    KnowledgeNode(
        knowledge_id=7,
        title="网络边缘的通信方式：客户-服务器 (C/S) 与对等 (P2P)",
        difficulty=0.6,
        importance=0.7,
        prerequisites=[6]
    ),
    KnowledgeNode(
        knowledge_id=8,
        title="分组交换的原理与核心思想",
        difficulty=0.6,
        importance=0.9,
        prerequisites=[1, 6]
    ),
    KnowledgeNode(
        knowledge_id=9,
        title="电路交换、报文交换与分组交换的对比",
        difficulty=0.7,
        importance=0.8,
        prerequisites=[8]
    ),
    KnowledgeNode(
        knowledge_id=10,
        title="计算机网络的定义与核心特征",
        difficulty=0.4,
        importance=0.8,
        prerequisites=[1, 3]
    ),
    KnowledgeNode(
        knowledge_id=11,
        title="按网络作用范围分类：LAN、MAN、WAN、PAN",
        difficulty=0.3,
        importance=0.6,
        prerequisites=[10]
    ),
    KnowledgeNode(
        knowledge_id=12,
        title="计算机网络体系结构的概念与分层思想",
        difficulty=0.7,
        importance=0.9,
        prerequisites=[10]
    ),
    KnowledgeNode(
        knowledge_id=13,
        title="网络协议的三要素",
        difficulty=0.4,
        importance=0.7,
        prerequisites=[12]
    ),
    KnowledgeNode(
        knowledge_id=14,
        title="五层协议体系结构及各层核心功能",
        difficulty=0.8,
        importance=0.95,
        prerequisites=[12, 13]
    ),
]


def get_sample_states():
    """获取示例学习状态"""
    from algorithms.recommendation import KnowledgeState

    return {
        1: KnowledgeState(
            knowledge_id=1,
            mastery=0.85,
            view_count=5,
            correct_count=3,
            wrong_count=0
        ),
        2: KnowledgeState(
            knowledge_id=2,
            mastery=0.6,
            view_count=3,
            correct_count=1,
            wrong_count=1
        ),
        3: KnowledgeState(
            knowledge_id=3,
            mastery=0.3,
            view_count=2,
            correct_count=0,
            wrong_count=0
        ),
        4: KnowledgeState(
            knowledge_id=4,
            mastery=0.1,
            view_count=1,
            correct_count=0,
            wrong_count=0
        ),
    }


def demo():
    """演示推荐算法"""
    from algorithms.recommendation import RecommendationEngine

    print("=" * 60)
    print("SmartEdu 学习推荐算法演示")
    print("=" * 60)

    engine = RecommendationEngine(SAMPLE_KNOWLEDGE_NODES)
    states = get_sample_states()

    print("\n当前学习状态:")
    for kid, state in states.items():
        print(f"  知识点 {kid}: 掌握度 {state.mastery:.0%}")

    print("\n下一步推荐:")
    recommendations = engine.get_next_recommendations(states, course_id=10, top_k=3)
    for idx, rec in enumerate(recommendations, 1):
        print(f"\n  {idx}. {rec.title}")
        print(f"     优先级: {rec.priority:.2f}")
        print(f"     原因: {rec.reason}")
        if rec.prerequisites:
            print(f"     前置: {rec.prerequisites}")

    print("\n完整学习路径:")
    path, total_time = engine.get_learning_path(states, course_id=10)
    for node in path[:10]:
        status = "✓" if states.get(node.knowledge_id, None) and states.get(node.knowledge_id).mastery >= 0.7 else "○"
        print(f"  {status} {node.order}. {node.title}")

    if len(path) > 10:
        print(f"  ... 还有 {len(path) - 10} 个知识点")

    print(f"\n预计总学习时间: {total_time} 分钟")


if __name__ == "__main__":
    demo()
