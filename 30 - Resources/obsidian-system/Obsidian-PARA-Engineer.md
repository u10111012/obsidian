# 工程师的第二大脑：Obsidian 文件夹体系设计

> 基于 Tiago Forte 《Building a Second Brain》PARA 方法论，针对前端 / 全栈工程师场景定制。

---

## 一、为什么工程师需要「第二大脑」

工程师每天面对的信息噪音：技术文档、Stack Overflow、RFC、设计稿、PRD、代码 Review 意见……大脑擅长**思考**，不擅长**存储**。Forte 的核心观点是：

> 把记忆外包给系统，把大脑算力留给创造。

三个核心问题是：
- **Capture**：只记值得再次用到的内容，不是复制粘贴一切
- **Organize**：按「可被行动到的程度」分类，而非按「主题」
- **Express**：笔记的终极目的是产出（代码、文档、分享、决策）

---

## 二、PARA 方法论简述

| 层级 | 定义 | 时效性 | 举例（工程师视角）|
|------|------|--------|------------------|
| **P**rojects | 有明确截止日期、需要主动推进的目标 | 短期（周/月）| 重构登录模块、上线 A/B 实验 |
| **A**reas | 持续负责、无截止日期的职责范围 | 长期（季/年）| 前端性能、团队工程规范 |
| **R**esources | 感兴趣或有用的参考资料 | 随时 | React 源码解读、CSS Grid 笔记 |
| **A**rchive | 已完成/暂停/不再活跃的内容 | 归档 | 旧项目文档、已离职团队 Wiki |

**关键原则**：文件夹顺序即优先级，P 在最上、A 归档在最下。每次打开 Obsidian 时，眼睛先看到最需要行动的内容。

---

## 三、推荐的 Obsidian 文件夹结构

```
📁 Vault/
│
├── 📁 00 - Inbox/                     # 快速捕获区（每周清空一次）
│   ├── 📄 daily-2024-01-15.md
│   └── 📄 random-thoughts.md
│
├── 📁 10 - Projects/                  # P：进行中的项目
│   ├── 📁 2024-Q1-redesign/           # 每个项目独立文件夹
│   │   ├── 📄 _index.md              # 项目总览（目标/进度/链接）
│   │   ├── 📄 tech-design.md
│   │   ├── 📄 meeting-notes.md
│   │   └── 📄 decisions.md           # 架构决策记录（ADR）
│   ├── 📁 side-project-chrome-ext/
│   └── 📁 onboarding-new-teammate/
│
├── 📁 20 - Areas/                     # A：持续维护的职责领域
│   ├── 📁 frontend-infra/             # 前端基础设施
│   │   ├── 📄 build-config.md
│   │   ├── 📄 ci-cd-notes.md
│   │   └── 📄 performance-budget.md
│   ├── 📁 engineering-standards/      # 团队规范
│   │   ├── 📄 code-review-checklist.md
│   │   ├── 📄 git-convention.md
│   │   └── 📄 naming-rules.md
│   ├── 📁 career/                     # 职业发展
│   │   ├── 📄 weekly-review.md
│   │   ├── 📄 1on1-notes.md
│   │   └── 📄 promotion-evidence.md  # 记录自己的影响力证据
│   └── 📁 learning-goals/             # 季度学习计划
│
├── 📁 30 - Resources/                 # R：技术参考资料库
│   ├── 📁 javascript/
│   │   ├── 📄 async-patterns.md
│   │   ├── 📄 prototype-chain.md
│   │   └── 📄 v8-engine-notes.md
│   ├── 📁 react/
│   │   ├── 📄 hooks-deep-dive.md
│   │   ├── 📄 reconciler-notes.md
│   │   └── 📄 performance-tips.md
│   ├── 📁 typescript/
│   │   ├── 📄 advanced-types.md
│   │   └── 📄 utility-types-cheatsheet.md
│   ├── 📁 css-layout/
│   ├── 📁 nodejs-backend/
│   ├── 📁 databases/
│   ├── 📁 system-design/
│   │   ├── 📄 api-design-patterns.md
│   │   └── 📄 caching-strategies.md
│   ├── 📁 devops-infra/
│   │   ├── 📄 docker-cheatsheet.md
│   │   └── 📄 k8s-basics.md
│   ├── 📁 books-articles/             # 读书笔记、精华文章摘录
│   │   └── 📄 building-a-second-brain.md
│   └── 📁 snippets/                   # 常用代码片段
│       ├── 📄 react-custom-hooks.md
│       └── 📄 regex-patterns.md
│
├── 📁 40 - Archive/                   # A：归档（完成 / 暂停）
│   ├── 📁 projects-2023/
│   └── 📁 old-team-wiki/
│
└── 📁 99 - Templates/                 # 模板（不参与 PARA 分类）
    ├── 📄 tpl-project-index.md
    ├── 📄 tpl-meeting-note.md
    ├── 📄 tpl-book-note.md
    └── 📄 tpl-weekly-review.md
```

---

## 四、每个分区的工程师使用场景

### 00 · Inbox — 快速捕获，不要整理

捕获时**不要思考放哪里**，直接扔进来。来源包括：
- 看到有趣的技术文章 → 贴链接 + 一句话为什么有用
- 会议中突然冒出的想法
- 需要查但当前没时间深究的问题

> **规则**：每周 Review 时清空 Inbox，把内容分配到 PARA 其他区域或删除。

---

### 10 · Projects — 以终为始，聚焦可交付物

每个项目建议包含：

```markdown
# 项目名称

## 目标
- [ ] 上线日期：2024-03-01
- [ ] 成功指标：首屏 LCP < 2s

## 相关链接
- PRD: [Confluence Link]
- Design: [Figma Link]
- PR: [GitHub Link]

## 决策日志
| 日期 | 决策内容 | 原因 |
|------|----------|------|
| 01-10 | 选择 SWR 而非 React Query | bundle size 更小 |

## 会议记录（倒序）
...
```

工程师专属建议：**架构决策记录（ADR）单独成文件**，避免决策原因随时间消失。

---

### 20 · Areas — 持续积累专业影响力

Areas 是最容易被忽视但最有长期价值的分区。对工程师来说：

- `engineering-standards/`：维护自己参与建立的规范，面试/晋升时可直接引用
- `career/`：每次 1on1、绩效评估之前回顾，积累「影响力证据」
- `frontend-infra/`：记录你对团队基础设施的贡献

> 判断一件事是否属于 Area：它有没有「完成」的时刻？没有的话就是 Area，不是 Project。

---

### 30 · Resources — 知识是有利息的资产

Forte 的**渐进式摘要（Progressive Summarization）**技巧：

```
层次 1：原始内容（贴链接 + 复制关键段落）
层次 2：粗体高亮（第一次阅读，标出最重要的句子）
层次 3：彩色高亮（第二次阅读，精华中的精华）
层次 4：执行摘要（用自己的话写 2-3 句总结）
```

工程师技术笔记建议格式：

```markdown
# React Suspense 深度解析

> 来源：https://...  | 阅读时间：2024-01-15

## 一句话总结
Suspense 让数据加载状态成为 UI 树的一部分，而不是命令式状态管理。

## 核心概念
...（自己的理解）

## 代码示例
​```tsx
// 可直接复制的示例
​```

## 待深入的问题
- [ ] Concurrent Mode 下的边界行为？
```

---

### 40 · Archive — 历史是最好的参考

完成的项目**立即归档**，不要留在 Projects 占用注意力。
归档不是删除，Obsidian 的全局搜索和反向链接依然有效。

---

## 五、CODE 工作流在工程中的应用

```
Capture  →  Organize  →  Distill  →  Express
  ↓              ↓            ↓           ↓
Inbox       PARA分类      渐进摘要    文档/分享/PR
```

| 工程场景 | Capture | Organize | Distill | Express |
|----------|---------|----------|---------|---------|
| 技术调研 | 读文章存 Inbox | 放 Resources | 提炼结论 | 技术方案文档 |
| Bug 排查 | 记录现象 | 放 Project | 标记根因 | Post-mortem |
| 读技术书 | 记金句 | 放 Books | 写摘要 | 团队分享 |
| 代码 Review | 记好坏 pattern | 放 Standards | 提炼规则 | 更新 Guideline |

---

## 六、实用技巧（Obsidian 专属）

### Tags vs 文件夹
- **文件夹** 用于 PARA 分类（归属于哪个行动层级）
- **Tags** 用于跨领域关联，例如 `#performance`、`#security`、`#react`

### 反向链接（Backlinks）活用
在每个 Project 的 index 中，用 `[[]]` 链接到 Resources 里的技术笔记，Obsidian 的 Graph View 会自动呈现知识网络。

### Daily Note 工程师写法
```markdown
## 今天做了什么
- 完成了 [[2024-Q1-redesign]] 的登录页重构

## 遇到的问题
- TypeScript 泛型约束报错 → 解决方案见 [[typescript/advanced-types]]

## 明天要做
- [ ] Code Review PR #234

## 有价值的发现（Inbox 候选）
- 发现 CSS `container-queries` 在现在的场景非常适用
```

---

## 七、迁移建议（从零开始 or 整理旧笔记）

如果你已经有一堆笔记，不要试图一次性整理好，这会产生大量焦虑而无实际产出。Forte 推荐的「刚够好」原则：

1. 先建好上面的文件夹结构
2. 把现在**正在进行的项目**相关笔记移入 Projects
3. 其他旧笔记**暂时全扔进 Archive** 的一个 `_unsorted/` 子文件夹
4. 只在「下次需要用到」时才整理那条笔记

> 「一个笔记只需要在**被用到的那一刻**足够有条理，而不是永远保持完美。」——Tiago Forte

---

*整理日期：2026-03*
*参考书目：Building a Second Brain — Tiago Forte (2022)*
