

Cookies（MDN 整理）

  


1. Cookie 是什麼

  

  

- Cookie 是伺服器送到瀏覽器、並由瀏覽器儲存的小段資料。
- 每次對同一伺服器發出請求時，瀏覽器會附帶相關 Cookie。
- 用於在無狀態的 HTTP 中維持使用者狀態。

  

  

  

用途

  

  

- 會話管理：登入、購物車、遊戲進度
- 個人化：語言、主題、偏好設定
- 追蹤：分析、廣告追蹤

  

  

  

  

  

2. 設定、更新與刪除 Cookie

  

  

  

設定（伺服器）

  

Set-Cookie: yummy_cookie=chocolate

Set-Cookie: tasty_cookie=strawberry

  

Expires（絕對時間）

  

Set-Cookie: id=a3fWa; Expires=Thu, 31 Oct 2021 07:28:00 GMT;

  

Max-Age（存活秒數）

  

Set-Cookie: id=a3fWa; Max-Age=2592000

  

- 若同時設定 Expires 與 Max-Age，Max-Age 優先
- 未設定則為 session cookie

  

  

  

更新 Cookie

  

Set-Cookie: id=new-value

或由 JavaScript 設定（無法更新 HttpOnly）：

document.cookie = "yummy_cookie=blueberry";

  

刪除 Cookie

  

Set-Cookie: session=; Max-Age=0;

  

  

  

  

3. 安全屬性（Security Attributes）

  

  

  

Secure

  

  

- 僅在 HTTPS 請求時附帶 Cookie

  

  

  

HttpOnly

  

  

- JavaScript 無法讀取此 Cookie
- 用於防範 XSS 竊取 Cookie

  

  

  

Domain

  

  

- 控制 Cookie 可被哪些網域使用
- 未設定 Domain → 只適用於設定它的主機（host-only）

  

  

  

Path

  

  

- 限制 Cookie 作用的路徑
- 例如 Path=/docs → 只在 /docs/* 請求中發送
- Path 非安全邊界

  

  

  

SameSite

  

  

- 控制跨站請求是否附帶 Cookie
- Strict：僅限同站
- Lax：同站＋部分 top-level navigation
- None：允許跨站，需搭配 Secure

  

  

  

  

  

4. Cookie 名稱前綴（Prefixes）

  

  

  

__Secure-

  

  

- 必須 Secure
- 必須由 HTTPS 設定

  

  

  

__Host-

  

  

- 必須 Secure
- 必須 Path=/
- 不可設定 Domain（僅作用於當前主機）

  

  

  

__Http-

  

  

- 必須 Secure
- 必須 HttpOnly

  

  

  

__Host-Http-

  

  

- 結合 Host 與 Http 規則
- 必須 Secure、HttpOnly、Path /、無 Domain

  

  

  

  

  

5. 隱私與追蹤（Privacy & Tracking）

  

  

- SameSite 能減少不必要的跨站 Cookie 傳送
- 第三方 Cookie 常被用做追蹤，瀏覽器逐漸封鎖或限制
- 封鎖可能影響第三方元件，例如社群分享、嵌入式內容

  

  

  

  

  

6. 法規（Regulations）

  

  

與 Cookie 有關的主要法規包括：

  

- GDPR
- ePrivacy Directive
- CCPA

  

  

常見要求：

  

- 通知使用者網站使用 Cookie
- 允許使用者拒絕部分或全部 Cookie
- 在拒絕 Cookie 情況下仍提供基本功能（視法規而定）

  

  

  



  

  