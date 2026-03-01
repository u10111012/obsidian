---
title: SQL Schema 架構設計
tags:
  - learning
  - sql
  - database
status: in-progress
date: 2026-03
source: ""
---

# 📘 SQL Schema 架構設計

> [!info] 學習目標
> 能夠從零設計出一個結構正確、可擴充、查詢效能良好的關聯式資料庫 Schema，並知道常見反模式該如何避開。

---

## 🗺️ 概念地圖

- 前置知識：基本 SQL 語法（SELECT / JOIN / WHERE）、資料型別
- 相關概念：[[K8S]]（部署環境）、[[onehub 權限 DB mermaid]]（實際案例參考）
- 延伸方向：Query 效能優化、分散式資料庫、NoSQL 取捨

---

## 📖 核心概念

### 1. 正規化（Normalization）

正規化是「消除資料重複」的系統性過程，確保每份資料只存在一個地方。

| 層級 | 規則 | 違反的例子 |
|------|------|----------|
| **1NF** | 每個欄位只存一個值（不存陣列、不存逗號分隔） | `tags = "sql,db,backend"` |
| **2NF** | 非主鍵欄位必須完全依賴整個主鍵（複合主鍵才會違反） | 訂單明細表用 `(order_id, product_id)` 當主鍵，但把 `product_name` 也放進來 |
| **3NF** | 非主鍵欄位之間不能互相依賴（消除傳遞依賴） | `zip_code → city → country`，三個欄位都放同一張表 |
| **BCNF** | 3NF 的強化版，每個決定因子都必須是候選鍵 | 少見，遇到再查 |

> [!tip] 一句話記憶
> 正規化 = **「每個事實只說一次」**。改一個地方，全部都對了。

> [!warning] 過度正規化也有問題
> 正規化到 3NF 通常就夠了。過度拆表會讓查詢需要大量 JOIN，效能反而變差。**根據讀寫比例決定要不要反正規化。**

---

### 2. 主鍵（Primary Key）設計

主鍵是每筆資料的唯一識別符，設計不好會造成長期麻煩。

**三種常見策略：**

| 類型 | 例子 | 優點 | 缺點 |
|------|------|------|------|
| 自增整數 `AUTO_INCREMENT` | `1, 2, 3…` | 簡單、索引效率高 | 暴露資料量、分散式難處理 |
| UUID v4 | `a1b2c3d4-…` | 全球唯一、不洩漏資訊 | 索引效率差（隨機插入導致 B-tree 碎片化） |
| UUID v7 / ULID | 時間排序的 UUID | 兼顧唯一性與插入效率 | 需要額外套件 |

> [!tip] 一句話記憶
> 內部服務用自增整數；對外 API 用 UUID v7 / ULID；永遠不要把業務欄位（email、手機號）當主鍵。

---

### 3. 關聯類型與實作

#### One-to-Many（最常見）

```mermaid
erDiagram
    USER {
        int id PK
        string name
        string email
    }
    ORDER {
        int id PK
        int user_id FK
        decimal total
        datetime created_at
    }
    USER ||--o{ ORDER : "places"
```

實作：FK 放在「多」那側的表（`ORDER.user_id`）。

---

#### Many-to-Many（中間表）

```mermaid
erDiagram
    USER {
        int id PK
        string name
    }
    ROLE {
        int id PK
        string name
    }
    USER_ROLE {
        int user_id FK
        int role_id FK
        datetime assigned_at
    }
    USER ||--o{ USER_ROLE : ""
    ROLE ||--o{ USER_ROLE : ""
```

> [!tip] 一句話記憶
> Many-to-Many = 必定需要一張**中間表**。中間表除了兩個 FK，也可以放關係的附屬資訊（如 `assigned_at`）。

---

#### Self-Referential（階層資料）

適合：組織架構、分類樹、留言串。

```mermaid
erDiagram
    CATEGORY {
        int id PK
        string name
        int parent_id FK
    }
    CATEGORY ||--o{ CATEGORY : "parent of"
```

> [!warning] 深層巢狀查詢很貴
> 查「所有子孫節點」需要遞迴 CTE（`WITH RECURSIVE`），層數多時效能差。如果層數固定，考慮用 **Closure Table** 或 **Materialized Path** 替代。

---

### 4. 索引策略（Index）

索引讓 `WHERE`、`JOIN`、`ORDER BY` 更快，但每個索引都會拖慢寫入（因為要同步維護）。

**基本規則：**

- `WHERE` 條件欄位 → 加索引
- `JOIN` 的 FK 欄位 → 加索引
- `ORDER BY` 欄位 → 考慮加索引
- 選擇性低的欄位（如 boolean、status 只有 3 種值）→ 通常不值得建索引
- 複合索引遵循**最左前綴原則**：`INDEX(a, b, c)` 可以服務 `WHERE a=?`、`WHERE a=? AND b=?`，但不能服務 `WHERE b=?`

> [!tip] 一句話記憶
> 索引是「用空間換時間」的取捨，**先用 `EXPLAIN` 看查詢計畫，再決定加不加**。

---

### 5. 軟刪除（Soft Delete）

直接 `DELETE` 資料是不可逆的危險操作。多數業務場景應改用軟刪除：

```sql
ALTER TABLE users ADD COLUMN deleted_at DATETIME NULL;

-- 刪除 = 記錄時間
UPDATE users SET deleted_at = NOW() WHERE id = 123;

-- 查詢時永遠過濾
SELECT * FROM users WHERE deleted_at IS NULL;
```

> [!warning] 軟刪除的陷阱
> 加了 `deleted_at` 後，**所有查詢都要記得加 `WHERE deleted_at IS NULL`**，否則會查到「已刪除」的資料。建議用 View 或 ORM 的 scope 封裝。

---

### 6. 時間欄位慣例

每張業務表幾乎都應有：

```sql
created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
updated_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
```

時區統一存 UTC，前端顯示時再轉換。

---

## ⚡ 實作練習

> [!todo] 練習清單
> - [ ] 設計一個「部落格系統」的 Schema（User / Post / Tag / Comment）
> - [ ] 把 OneHub 的 [[onehub 權限 DB mermaid]] 對照本篇概念，找出用了哪些設計模式
> - [ ] 用 `EXPLAIN` 跑一條現有的慢查詢，嘗試加索引優化
> - [ ] 設計一個支援軟刪除的 User 表，並用 View 封裝過濾邏輯

---

## ❓ 還沒弄懂的問題

> [!question] 待釐清
> - Closure Table vs. Materialized Path 各自的適用場景？
> - MySQL InnoDB 的 clustered index 如何影響主鍵選擇？
> - 什麼情況下應該反正規化（denormalize）？

---

## 📚 參考資源

| 資源 | 類型 | 備註 |
|------|------|------|
| [Use The Index, Luke](https://use-the-index-luke.com) | 網站 | 索引策略的聖經，免費 |
| Database Design for Mere Mortals — M. Hernandez | 書 | 正規化講得最清楚 |
| [SQL Style Guide — Simon Holywell](https://www.sqlstyle.guide) | 網站 | 命名規範參考 |

---

## 💡 學到的東西（用自己的話）

<!-- 學完後用白話填這裡，假裝在解釋給完全不懂的人聽 -->
