---
title: React Query
date: 2026-03-01
tags:
  - 前端
  - react
  - 非同步
  - 資料管理
aliases:
  - TanStack Query
status: done
---

# React Query

React Query（現稱 TanStack Query）是一套專門處理==伺服器狀態==的資料管理函式庫，解決了 `useEffect` + `useState` 自己管理 API 的種種痛點。

> [!info] 核心概念
> React Query 把資料分成兩種：
> - **Server State**（伺服器狀態）：來自 API 的資料，需要同步、快取、重新驗證 → React Query 負責
> - **Client State**（客戶端狀態）：UI 狀態、表單值 → 仍用 useState / Zustand / Redux

---

## 安裝

```bash
npm install @tanstack/react-query
# 建議搭配 DevTools
npm install @tanstack/react-query-devtools
```

---

## 基本設定

```tsx
// main.tsx
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,  // 5 分鐘內不重新 fetch
      retry: 2,                   // 失敗最多重試 2 次
    },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <MyApp />
      <ReactQueryDevtools initialIsOpen={false} />
    </QueryClientProvider>
  )
}
```

---

## useQuery — 讀取資料

```tsx
import { useQuery } from '@tanstack/react-query'

function UserProfile({ userId }: { userId: number }) {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['user', userId],   // cache key，userId 變了就重新 fetch
    queryFn: () => fetch(`/api/users/${userId}`).then(res => res.json()),
    staleTime: 1000 * 30,         // 30 秒內視為新鮮，不重 fetch
  })

  if (isLoading) return <div>Loading...</div>
  if (isError) return <div>Error: {error.message}</div>

  return <div>{data.name}</div>
}
```

> [!tip] queryKey 命名慣例
> 用陣列結構，從粗到細：
> ```ts
> ['users']               // 所有 users
> ['users', userId]       // 特定 user
> ['users', userId, 'posts']  // 特定 user 的 posts
> ```
> key 相同就共用快取，==改 key 就重新 fetch==。

---

## useMutation — 寫入資料

```tsx
import { useMutation, useQueryClient } from '@tanstack/react-query'

function UpdateUserForm({ userId }: { userId: number }) {
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: (newName: string) =>
      fetch(`/api/users/${userId}`, {
        method: 'PATCH',
        body: JSON.stringify({ name: newName }),
      }).then(res => res.json()),

    onSuccess: () => {
      // 讓 user 快取失效，觸發重新 fetch
      queryClient.invalidateQueries({ queryKey: ['user', userId] })
    },
  })

  return (
    <button
      onClick={() => mutation.mutate('新名字')}
      disabled={mutation.isPending}
    >
      {mutation.isPending ? '儲存中...' : '儲存'}
    </button>
  )
}
```

---

## 常用參數速查

### useQuery 選項

| 參數 | 預設值 | 說明 |
|------|--------|------|
| `staleTime` | `0` | 多久後資料視為過期（ms） |
| `gcTime` | `5 分鐘` | 無人訂閱後快取保留多久 |
| `retry` | `3` | 失敗重試次數 |
| `enabled` | `true` | `false` 時不發 request |
| `refetchOnWindowFocus` | `true` | 視窗重新聚焦時重新 fetch |
| `placeholderData` | — | 還在 loading 時先顯示的假資料 |

### useQuery 回傳狀態

| 狀態 | 說明 |
|------|------|
| `isLoading` | 第一次 fetch 中（無快取） |
| `isFetching` | 任何 fetch 中（含背景更新） |
| `isSuccess` | fetch 成功 |
| `isError` | fetch 失敗 |
| `isPaused` | 離線暫停中 |

---

## 進階用法

### Dependent Query（依賴查詢）

```tsx
// 先拿 user，再用 user.teamId 拿 team
const { data: user } = useQuery({
  queryKey: ['user', userId],
  queryFn: () => fetchUser(userId),
})

const { data: team } = useQuery({
  queryKey: ['team', user?.teamId],
  queryFn: () => fetchTeam(user!.teamId),
  enabled: !!user?.teamId,  // user 拿到才執行
})
```

### Optimistic Update（樂觀更新）

```tsx
const mutation = useMutation({
  mutationFn: updateTodo,
  onMutate: async (newTodo) => {
    // 先取消進行中的 refetch，避免蓋掉樂觀更新
    await queryClient.cancelQueries({ queryKey: ['todos'] })
    // 備份舊資料
    const previousTodos = queryClient.getQueryData(['todos'])
    // 樂觀更新快取
    queryClient.setQueryData(['todos'], (old) => [...old, newTodo])
    return { previousTodos }
  },
  onError: (err, newTodo, context) => {
    // 失敗就還原
    queryClient.setQueryData(['todos'], context.previousTodos)
  },
  onSettled: () => {
    queryClient.invalidateQueries({ queryKey: ['todos'] })
  },
})
```

### useInfiniteQuery（無限捲動）

```tsx
const { data, fetchNextPage, hasNextPage } = useInfiniteQuery({
  queryKey: ['posts'],
  queryFn: ({ pageParam }) => fetchPosts({ page: pageParam }),
  initialPageParam: 1,
  getNextPageParam: (lastPage, pages) => lastPage.nextPage ?? undefined,
})
```

---

## 與其他概念的關係

- [[前端相關知識/Cookies]] — API 請求常需要帶 Cookie 做身份驗證
- [[工作單/Error Minified React error]] — React hooks 規則同樣適用於 useQuery

---

> [!warning] 常見錯誤
> - `queryKey` 忘記帶動態參數（如 `userId`），導致不同使用者共用同一份快取
> - 在 `queryFn` 裡沒有 throw error，React Query 會誤判為成功
> - 濫用 `invalidateQueries` 造成過多不必要的 refetch，應優先考慮 `setQueryData`

> [!faq]- 什麼時候不該用 React Query？
> 若資料完全來自客戶端（如表單狀態、UI 開關），就不需要 React Query，直接用 `useState` 或 Zustand 即可。
