---
title: React Query 設計模式
date: 2026-03-01
tags:
  - 前端
  - react
  - 非同步
  - 資料管理
  - design-pattern
aliases:
  - React Query Patterns
status: done
---

# React Query 設計模式

本篇整理常見的 React Query 設計模式，適合在中大型專案中使用，目標是讓程式碼==更易維護、更易測試、更少重複==。

> [!info] 前置知識
> 本篇假設你已熟悉 React Query 基本用法（`useQuery`、`useMutation`）。
> 若還不熟悉，請先閱讀 [[React Query]]。

---

## 1. Custom Hook Pattern（自訂 Hook 封裝）

> [!tip] 核心概念
> 把 `useQuery` / `useMutation` 包進==領域專屬的 custom hook==，讓元件不需要知道 query key 和 fetcher 的細節。

### 為什麼這樣做？

- 元件只關心「我要什麼資料」，不管「怎麼取」
- query key 集中在一個地方，修改不會漏掉
- 方便寫單元測試（mock hook 即可）

### 範例

```ts
// hooks/useUser.ts
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { fetchUser, updateUser } from '@/api/users'

export function useUser(userId: number) {
  return useQuery({
    queryKey: ['users', userId],
    queryFn: () => fetchUser(userId),
    enabled: !!userId,
  })
}

export function useUpdateUser(userId: number) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: { name: string; email: string }) =>
      updateUser(userId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users', userId] })
    },
  })
}
```

```tsx
// components/UserProfile.tsx
function UserProfile({ userId }: { userId: number }) {
  const { data: user, isLoading } = useUser(userId)
  const updateUser = useUpdateUser(userId)

  if (isLoading) return <Spinner />

  return (
    <div>
      <h1>{user.name}</h1>
      <button onClick={() => updateUser.mutate({ name: '新名字', email: user.email })}>
        改名
      </button>
    </div>
  )
}
```

---

## 2. Query Key Factory Pattern（Query Key 工廠）

> [!tip] 核心概念
> 用一個==工廠物件==集中管理所有 query key，避免散落各處的魔法字串。

### 為什麼這樣做？

- 修改 key 結構只需改一個地方
- `invalidateQueries` 可以精準或模糊匹配（利用 key 陣列的前綴）
- TypeScript 有完整型別提示

### 範例

```ts
// queryKeys/userKeys.ts
export const userKeys = {
  all: ['users'] as const,
  lists: () => [...userKeys.all, 'list'] as const,
  list: (filters: UserFilters) => [...userKeys.lists(), filters] as const,
  details: () => [...userKeys.all, 'detail'] as const,
  detail: (id: number) => [...userKeys.details(), id] as const,
}

// 使用範例
useQuery({
  queryKey: userKeys.detail(userId),   // ['users', 'detail', 123]
  queryFn: () => fetchUser(userId),
})

// 失效所有 user 相關快取
queryClient.invalidateQueries({ queryKey: userKeys.all })

// 只失效列表
queryClient.invalidateQueries({ queryKey: userKeys.lists() })
```

> [!warning] 注意
> Query Key Factory 和 Custom Hook Pattern 要搭配使用，hook 裡引用 `userKeys.detail(id)`，而不是直接寫字串陣列。

---

## 3. API Layer Separation Pattern（API 層分離）

> [!tip] 核心概念
> 把 HTTP 請求邏輯抽出來放在獨立的 `api/` 模組，hook 只負責==用 React Query 包裝==，不直接寫 `fetch`。

### 資料夾結構

```
src/
├── api/
│   └── users.ts        ← 純 async 函式，不含 React
├── hooks/
│   └── useUser.ts      ← 引用 api/ + React Query
└── components/
    └── UserProfile.tsx ← 引用 hooks/
```

### 範例

```ts
// api/users.ts（純 async 函式，可獨立測試）
import { apiClient } from './client'

export type User = {
  id: number
  name: string
  email: string
}

export async function fetchUser(id: number): Promise<User> {
  const res = await apiClient.get(`/users/${id}`)
  if (!res.ok) throw new Error(`Failed to fetch user ${id}`)
  return res.json()
}

export async function updateUser(id: number, payload: Partial<User>): Promise<User> {
  const res = await apiClient.patch(`/users/${id}`, payload)
  if (!res.ok) throw new Error('Update failed')
  return res.json()
}
```

```ts
// hooks/useUser.ts（只負責 React Query 整合）
import { useQuery } from '@tanstack/react-query'
import { fetchUser } from '@/api/users'
import { userKeys } from '@/queryKeys/userKeys'

export function useUser(userId: number) {
  return useQuery({
    queryKey: userKeys.detail(userId),
    queryFn: () => fetchUser(userId),
  })
}
```

---

## 4. Select Pattern（資料轉換）

> [!tip] 核心概念
> 用 `select` 選項在 hook 層==轉換 / 篩選==原始 API 資料，讓元件拿到的資料是它真正需要的形狀。

### 優點

- API 快取只存一份原始資料，`select` 在訂閱時才執行
- `select` 回傳值不同才觸發重新渲染，可==減少不必要的 re-render==
- 多個元件訂閱同一個 query，但各自用不同 `select` 取不同欄位

### 範例

```ts
// 只取 name，其他欄位更新時此元件不會重新渲染
function useUserName(userId: number) {
  return useQuery({
    queryKey: userKeys.detail(userId),
    queryFn: () => fetchUser(userId),
    select: (user) => user.name,  // 只回傳 name
  })
}

// 取轉換後的資料
function useUserDisplayInfo(userId: number) {
  return useQuery({
    queryKey: userKeys.detail(userId),
    queryFn: () => fetchUser(userId),
    select: (user) => ({
      displayName: `${user.firstName} ${user.lastName}`,
      initials: `${user.firstName[0]}${user.lastName[0]}`,
      avatarUrl: user.avatar ?? '/default-avatar.png',
    }),
  })
}
```

> [!warning] 注意
> `select` 函式建議用 `useCallback` 包裝或定義在元件外部，避免每次 render 都產生新的函式參考，導致不必要的重新計算。

---

## 5. Prefetch Pattern（預先載入）

> [!tip] 核心概念
> 在使用者==滑鼠懸停==或路由跳轉前，提前呼叫 `prefetchQuery` 把資料載入快取，讓實際進入頁面時感覺瞬間載入。

### 範例：滑鼠懸停預先載入

```tsx
// components/UserList.tsx
import { useQueryClient } from '@tanstack/react-query'

function UserRow({ user }: { user: UserSummary }) {
  const queryClient = useQueryClient()

  const handleMouseEnter = () => {
    // 懸停時預先載入詳細資料
    queryClient.prefetchQuery({
      queryKey: userKeys.detail(user.id),
      queryFn: () => fetchUser(user.id),
      staleTime: 1000 * 60,  // 1 分鐘內不重複 prefetch
    })
  }

  return (
    <tr onMouseEnter={handleMouseEnter}>
      <td>{user.name}</td>
      <td>
        <Link to={`/users/${user.id}`}>查看詳情</Link>
      </td>
    </tr>
  )
}
```

### 範例：路由層級 Prefetch（React Router v6）

```ts
// router.ts
const userDetailRoute = {
  path: '/users/:id',
  loader: async ({ params }) => {
    await queryClient.prefetchQuery({
      queryKey: userKeys.detail(Number(params.id)),
      queryFn: () => fetchUser(Number(params.id)),
    })
    return null
  },
  element: <UserDetailPage />,
}
```

---

## 6. Suspense Pattern（Suspense 整合）

> [!tip] 核心概念
> React Query v5 提供 `useSuspenseQuery`，讓資料載入狀態由 `<Suspense>` 和 `<ErrorBoundary>` 處理，元件本體==永遠假設資料已存在==。

### 優點

- 元件邏輯更簡潔，不需要 `if (isLoading)` 和 `if (isError)`
- 多個 Suspense 查詢可以自動並行，搭配 `useSuspenseQueries`

### 範例

```tsx
// components/UserDetail.tsx（不需要處理 loading / error）
import { useSuspenseQuery } from '@tanstack/react-query'

function UserDetail({ userId }: { userId: number }) {
  const { data: user } = useSuspenseQuery({
    queryKey: userKeys.detail(userId),
    queryFn: () => fetchUser(userId),
  })

  // data 一定存在，直接使用
  return <h1>{user.name}</h1>
}
```

```tsx
// pages/UserPage.tsx（用 Suspense + ErrorBoundary 包裝）
import { Suspense } from 'react'
import { ErrorBoundary } from 'react-error-boundary'

function UserPage({ userId }: { userId: number }) {
  return (
    <ErrorBoundary
      fallback={<div>載入失敗，請重試</div>}
      onError={(error) => console.error(error)}
    >
      <Suspense fallback={<Skeleton />}>
        <UserDetail userId={userId} />
      </Suspense>
    </ErrorBoundary>
  )
}
```

> [!warning] 注意
> `useSuspenseQuery` 在 v5 才正式引入。v4 的 `suspense: true` 選項已棄用。

---

## 7. Optimistic Update Pattern（樂觀更新）

> [!tip] 核心概念
> ==先更新 UI，再等 API 確認==。若 API 失敗，自動還原。適用於點讚、勾選待辦等「快速回饋感」重要的互動。

### 完整 TypeScript 範例

```ts
// hooks/useTodos.ts
type Todo = { id: number; text: string; done: boolean }

export function useToggleTodo() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (todo: Todo) =>
      apiClient.patch(`/todos/${todo.id}`, { done: !todo.done }),

    onMutate: async (todo: Todo) => {
      // 1. 取消進行中的 refetch，避免蓋掉樂觀更新
      await queryClient.cancelQueries({ queryKey: ['todos'] })

      // 2. 備份目前快取（用於還原）
      const previousTodos = queryClient.getQueryData<Todo[]>(['todos'])

      // 3. 立即更新 UI（樂觀更新）
      queryClient.setQueryData<Todo[]>(['todos'], (old = []) =>
        old.map((t) => (t.id === todo.id ? { ...t, done: !t.done } : t))
      )

      // 4. 把備份傳給 onError context
      return { previousTodos }
    },

    onError: (_err, _todo, context) => {
      // API 失敗：還原備份
      if (context?.previousTodos) {
        queryClient.setQueryData(['todos'], context.previousTodos)
      }
    },

    onSettled: () => {
      // 無論成功或失敗，最後都重新 fetch 以確保同步
      queryClient.invalidateQueries({ queryKey: ['todos'] })
    },
  })
}
```

---

## 8. Polling Pattern（輪詢）

> [!tip] 核心概念
> 用 `refetchInterval` 讓 React Query ==定時重新 fetch==，適合需要即時更新但不值得用 WebSocket 的場景。

### 範例：任務進度追蹤

```tsx
function JobStatus({ jobId }: { jobId: string }) {
  const { data: job } = useQuery({
    queryKey: ['jobs', jobId],
    queryFn: () => fetchJob(jobId),
    // 每 3 秒輪詢一次，但任務完成後停止
    refetchInterval: (query) => {
      if (query.state.data?.status === 'completed') return false
      return 3000
    },
    // 視窗失焦時也繼續輪詢
    refetchIntervalInBackground: true,
  })

  return (
    <div>
      <p>狀態：{job?.status}</p>
      <progress value={job?.progress} max={100} />
    </div>
  )
}
```

> [!warning] 注意
> 輪詢會持續發 HTTP 請求，確認後端能承受。任務完成後記得讓 `refetchInterval` 回傳 `false` 停止輪詢。

---

## 9. Global Error Handling Pattern（全域錯誤處理）

> [!tip] 核心概念
> 在 `QueryClient` 的 `QueryCache` 設定 `onError` callback，統一處理常見錯誤（401 跳轉、顯示 toast），避免每個 hook 都重複寫。

### 範例

```ts
// lib/queryClient.ts
import { QueryClient, QueryCache } from '@tanstack/react-query'
import { toast } from 'sonner'
import { router } from '@/router'

export const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error, query) => {
      // 略過已在 query 層自行處理的錯誤
      if (query.meta?.suppressGlobalError) return

      if (error instanceof ApiError) {
        if (error.status === 401) {
          // 未授權：跳到登入頁
          router.navigate('/login')
          return
        }
        if (error.status === 403) {
          toast.error('您沒有權限執行此操作')
          return
        }
      }

      // 其他錯誤：顯示通用錯誤訊息
      toast.error(`發生錯誤：${error.message}`)
    },
  }),

  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,
      retry: 2,
    },
  },
})
```

```ts
// 特定 query 不觸發全域錯誤處理
useQuery({
  queryKey: ['user', userId],
  queryFn: fetchUser,
  meta: { suppressGlobalError: true },  // 自己處理錯誤
})
```

---

## 模式總覽

| 模式 | 解決的問題 | 使用時機 |
|------|-----------|---------|
| Custom Hook | 元件與 query 邏輯耦合 | 幾乎所有情況 |
| Query Key Factory | magic string、key 不一致 | 中大型專案 |
| API Layer Separation | fetch 邏輯散落元件中 | 中大型專案 |
| Select | 不必要的 re-render | 訂閱大型物件的部分欄位 |
| Prefetch | 頁面跳轉有延遲感 | 清單 → 詳情頁 |
| Suspense | loading/error 樣板程式碼多 | React 18+、新專案 |
| Optimistic Update | 互動回饋慢 | 點讚、勾選、拖曳排序 |
| Polling | 需要即時資料但不用 WebSocket | 任務進度、訂單狀態 |
| Global Error Handling | 每個 hook 重複寫錯誤處理 | 統一 401/403/500 處理 |

---

## 常見反模式（Anti-patterns）

> [!warning] 避免這些寫法

1. **在元件裡直接寫 query key 字串**
   ```ts
   // ❌ 散落各處，難以維護
   useQuery({ queryKey: ['users', userId], ... })

   // ✅ 用 Query Key Factory
   useQuery({ queryKey: userKeys.detail(userId), ... })
   ```

2. **`queryFn` 裡沒有拋出錯誤**
   ```ts
   // ❌ React Query 會誤判為成功
   queryFn: async () => {
     const res = await fetch('/api/user')
     return res.json()  // 就算 4xx/5xx 也不拋錯
   }

   // ✅ 明確拋出錯誤
   queryFn: async () => {
     const res = await fetch('/api/user')
     if (!res.ok) throw new Error(res.statusText)
     return res.json()
   }
   ```

3. **過度使用 `invalidateQueries`**
   ```ts
   // ❌ 每次 mutation 都失效所有 user 快取
   queryClient.invalidateQueries({ queryKey: ['users'] })

   // ✅ 精準失效，或用 setQueryData 直接更新
   queryClient.invalidateQueries({ queryKey: userKeys.detail(userId) })
   ```

4. **把 Server State 放進 `useState`**
   ```ts
   // ❌ 自己用 useEffect + useState 管 API 資料
   const [user, setUser] = useState(null)
   useEffect(() => { fetch('/api/user').then(setUser) }, [])

   // ✅ 這正是 React Query 存在的理由
   const { data: user } = useQuery(...)
   ```

---

## 相關筆記

- [[React Query]] — 基礎概念、`useQuery`、`useMutation`、常用參數
- [[Cookies]] — API 請求的身份驗證
