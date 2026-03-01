## 🎯 目標：在 GitLab 實現 GitHub Claude Code Action 的功能

### GitHub Actions 的功能清單

|功能|描述|
|---|---|
|@claude mention|在 Issue/MR comment 中 @claude 觸發|
|Issue 處理|讀取 Issue → 實作 → 創建 MR|
|PR Review|分析 PR diff → 提供建議|
|PR Comment|在 PR comment 中回應問題|
|自動回覆|在原始 comment 下回覆結果|
|進度追蹤|動態更新 checkbox 顯示進度|
|隔離環境|每個任務在獨立 runner 中執行|

---

## 🏗️ GitLab 實作藍圖

### 架構概覽

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              GitLab                                      │
│  ┌─────────────┐     ┌─────────────┐     ┌─────────────┐                │
│  │   Issue     │     │     MR      │     │ MR Comment  │                │
│  │  @claude    │     │   @claude   │     │   @claude   │                │
│  └──────┬──────┘     └──────┬──────┘     └──────┬──────┘                │
│         │                   │                   │                        │
│         └───────────────────┼───────────────────┘                        │
│                             ↓                                            │
│                    GitLab Webhook                                        │
│                    (Note events)                                         │
└─────────────────────────────┬───────────────────────────────────────────┘
                              ↓
┌─────────────────────────────┴───────────────────────────────────────────┐
│                            n8n Workflow                                  │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────────────────┐  │
│  │ Webhook  │ → │ Filter   │ → │ Parse    │ → │ Trigger Pipeline     │  │
│  │ Receiver │   │ @claude  │   │ Context  │   │ with variables       │  │
│  └──────────┘   └──────────┘   └──────────┘   └──────────────────────┘  │
└─────────────────────────────┬───────────────────────────────────────────┘
                              ↓
┌─────────────────────────────┴───────────────────────────────────────────┐
│                      GitLab CI Pipeline                                  │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                     claude-agent job                              │   │
│  │  1. 讀取 Issue/MR 內容                                            │   │
│  │  2. 發送「正在處理」comment                                        │   │
│  │  3. Claude Code 執行任務                                          │   │
│  │  4. Git 操作 (branch, commit, push)                               │   │
│  │  5. 創建 MR (如果是 Issue 觸發)                                    │   │
│  │  6. 更新 comment 結果                                             │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

### 第一層：GitLab Webhook 設定

|項目|設定|
|---|---|
|觸發事件|✅ Comments (Note events)|
|URL|n8n webhook endpoint|
|Payload|Issue/MR metadata + comment 內容|

---

### 第二層：n8n Workflow

```
┌─────────────────────────────────────────────────────────────────────┐
│                         n8n Workflow                                 │
│                                                                      │
│  [Webhook] → [IF: @claude?] → [Set: Parse] → [HTTP: Trigger CI]     │
│                    │                                                 │
│                    ↓ (false)                                         │
│               [No Action]                                            │
└─────────────────────────────────────────────────────────────────────┘
```

**解析後傳遞的變數：**

|變數名|說明|範例|
|---|---|---|
|AI_TRIGGER_TYPE|觸發來源類型|issue / mr / mr_comment|
|AI_ISSUE_IID|Issue 編號|123|
|AI_MR_IID|MR 編號|456|
|AI_FLOW_INPUT|@claude 後的指令|請修復這個 bug|
|AI_AUTHOR|觸發者|leo.lin|
|AI_COMMENT_ID|Comment ID|789|

---

### 第三層：GitLab CI Job 設計

#### Job 1: claude-review (MR 自動審查)

```
觸發：MR 建立/更新
功能：
  1. 讀取 diff
  2. Claude 分析代碼
  3. 發送 review comment
```

#### Job 2: claude-agent (互動式 Agent)

```
觸發：n8n trigger (當 @claude 被呼叫)
功能：
  ├── Issue 模式
  │   1. 讀取 Issue 內容
  │   2. 創建分支 claude/issue-{IID}
  │   3. Claude 實作功能
  │   4. 提交並推送
  │   5. 創建 Draft MR
  │   6. 在 Issue 回覆 MR 連結
  │
  └── MR 模式
      1. 讀取 MR 內容 + diff
      2. Checkout source branch
      3. Claude 執行指令
      4. 提交並推送
      5. 在 MR 回覆結果
```

---

### 支援的指令範例

|場景|指令|行為|
|---|---|---|
|Issue|@claude 請實作這個功能|讀取 Issue → 創建 MR|
|Issue|@claude 分析一下這個問題|分析 Issue → 回覆建議|
|MR|@claude review|審查 diff → 回覆建議|
|MR|@claude 修復 lint 錯誤|修改代碼 → 推送|
|MR|@claude 加上單元測試|新增測試 → 推送|

---

### 需要的 GitLab 設定

|項目|說明|
|---|---|
|**CI/CD Variables**||
|ANTHROPIC_API_KEY|Claude API Key|
|GITLAB_API_TOKEN|讀取/寫入 Issue、MR、Comment|
|GITLAB_PUSH_TOKEN|Git push 權限|
|**Pipeline Trigger**||
|Trigger Token|供 n8n 觸發 pipeline|
|**Webhook**||
|Note events|監聽 comment 事件|

---

### 與 GitHub Actions 功能對比

|功能|GitHub Actions|GitLab + n8n|
|---|---|---|
|@claude mention|✅ 原生支援|✅ via Webhook + n8n|
|Issue → MR|✅ 原生支援|✅ claude-agent job|
|PR/MR Review|✅ 原生支援|✅ claude-review job|
|進度更新|✅ checkbox 動態更新|⚠️ 需額外實作 (編輯 comment)|
|隔離環境|✅ GitHub Runner|✅ GitLab Runner|
|設定複雜度|低 (單一 YAML)|中 (YAML + n8n + Webhook)|

---

## 下一步

你想要：

1. **先實作哪個部分？**
    
    - [ ]  n8n Workflow 詳細設計
    - [ ]  GitLab CI YAML 詳細設計
    - [ ]  GitLab Webhook 設定指南
2. **要不要加入進階功能？**
    
    - [ ]  進度追蹤（動態編輯 comment）
    - [ ]  權限控制（只允許特定用戶觸發）
    - [ ]  自訂 trigger phrase（改用 /claude 而非 @claude）

請告訴我你想要先做哪部分，我會給你詳細的實作步驟。

---

**Sources:**

- [Claude Code GitHub Actions - Official Docs](https://code.claude.com/docs/en/github-actions)
- [anthropics/claude-code-action - GitHub](https://github.com/anthropics/claude-code-action)
- [Claude Code Action - GitHub Marketplace](https://github.com/marketplace/actions/claude-code-action-official)