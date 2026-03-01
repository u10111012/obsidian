
# /api/Auth/validate 串接說明  
  
## Context  
  
用戶想了解 `/api/Auth/validate` 這個 endpoint 如何串接。經過完整 codebase 探索後發現：**這個 endpoint 並非定義在 ONEHub Admin 專案內部，而是由 ONEHub Admin 去呼叫外部認證服務 (External Auth Service) 所提供的 endpoint。**  
  
## 關鍵發現  
  
### `/api/Auth/validate` 的角色  
  
- **不是**內部 endpoint（在 ONEHub.WebApi 中沒有定義）  
- **是**外部認證服務的 endpoint  
- ONEHub Admin 透過 `ExternalAuthService` 呼叫此外部 endpoint 來驗證 SSO token  
  
---  
  
## 完整串接流程  
  
### 1. Frontend 發起 SSO 登入  
  
前端呼叫：`POST /api/auth/sso`  
  
### 2. WebApi Layer - AuthEndpoints 接收請求  
  
**檔案位置：** `src/ONEHub.WebApi/Features/Auth/AuthEndpoints.cs` (110-136行)  
  
```csharp  
private static async Task<Results<Ok<Result<SsoResponse>>, UnauthorizedHttpResult>> Sso(  
    IHttpContextAccessor contextAccessor,    IMediator mediator){  
    // 1. 從 cookie 中取得外部認證 token    var externalAuthToken = HttpContextUtils.GetCookie(        contextAccessor.HttpContext,        CookieKeys.EXTERNAL_AUTH_TOKEN    );    var externalRefreshToken = HttpContextUtils.GetCookie(        contextAccessor.HttpContext,        CookieKeys.EXTERNAL_REFRESH_TOKEN    );  
    // 2. 建立 MediatR Command    var command = new SsoCommand    {        ExternalAccessToken = externalAuthToken,        ExternalRefreshToken = externalRefreshToken    };  
    // 3. 透過 MediatR 發送 command    var result = await mediator.Send(command);  
    // 4. 設定內部 token 到 cookie    if (result.IsSuccess && result.Data is not null)    {        HttpContextUtils.SetCookie(contextAccessor.HttpContext,            CookieKeys.INTERNAL_ACCESS_TOKEN, result.Data.AccessToken);        HttpContextUtils.SetCookie(contextAccessor.HttpContext,            CookieKeys.INTERNAL_REFRESH_TOKEN, result.Data.RefreshToken);        return TypedResults.Ok(result);    }  
    return TypedResults.Unauthorized();}  
```  
  
### 3. Application Layer - SsoCommand & SsoHandler  
  
**檔案位置：** `src/ONEHub.Application/Features/Auth/Commands/SsoCommand.cs` (15-98行)  
  
**Command 定義：**  
```csharp  
public class SsoCommand : BaseCommand<SsoResponse>  
{  
    public string ExternalAccessToken { get; set; } = string.Empty;    public string? ExternalRefreshToken { get; set; }}  
  
public record SsoResponse(string AccessToken, string RefreshToken);  
```  
  
**Handler 執行流程：**  
```csharp  
public class SsoHandler(  
    IExternalAuthService externalAuthService,  // 關鍵服務！  
    IJwtTokenService jwtTokenService,    ICacheProvider cacheProvider,    IAuthRepository authRepository,    IOptions<JwtSetting> jwtSetting)    : IRequestHandler<SsoCommand, Result<SsoResponse>>{  
    public async Task<Result<SsoResponse>> Handle(SsoCommand request, CancellationToken cancellationToken)    {        // ===== 步驟 1: 呼叫外部認證服務驗證 token =====        var validationResult = await externalAuthService.ValidateTokenAsync(            request.ExternalAccessToken        );  
        // ===== 步驟 2: 如果 token 過期，嘗試用 refresh token 更新 =====        if (validationResult.IsFailure)        {            if (validationResult.Error.Code == AuthError.ExpiredToken.Code                && !string.IsNullOrEmpty(request.ExternalRefreshToken))            {                // 呼叫外部 refresh token endpoint                var refreshResult = await externalAuthService.RefreshTokenAsync(                    request.ExternalRefreshToken                );                if (refreshResult.IsFailure)                    return Result<SsoResponse>.Failure(AuthError.InvalidToken);  
                // 用新的 access token 重新驗證  
                validationResult = await externalAuthService.ValidateTokenAsync(                    refreshResult.Data!                );                if (validationResult.IsFailure)                    return Result<SsoResponse>.Failure(validationResult.Error);            }            else                return Result<SsoResponse>.Failure(validationResult.Error);        }  
        // ===== 步驟 3: 取得驗證後的使用者資料 =====        var user = validationResult.Data;        if (user is null)            return Result<SsoResponse>.Failure(AuthError.Unauthorized);  
        // ===== 步驟 4: 同步使用者到內部資料庫 =====        try        {            var createUserParam = new CreateUserParam            {                UserName = user.UserName,                PasswordHash = user.PasswordHash,                IsAdmin = user.IsAdmin,                UserId = user.UserId,                Ip = request.Ip,                Host = request.Host            };            await authRepository.CreateUserAsync(createUserParam);        }        catch (Exception ex)        {            // 即使同步失敗也繼續（graceful failure）  
            await Logger.Log.InfoAsync($"Failed to sync user {user.UserId} to database during SSO login. Error: {ex.Message}");        }  
        // ===== 步驟 5: 產生內部 JWT tokens =====        var accessToken = jwtTokenService.GenerateAccessToken(user);        var refreshToken = jwtTokenService.GenerateRefreshToken();  
        // ===== 步驟 6: 將 refresh token 存入 Redis cache =====        var cacheKey = $"{CacheKeys.INTERNAL_REFRESH_TOKEN}:{user.UserId}:{refreshToken}";        var expirationTimeSpan = TimeSpan.FromDays(jwtSetting.Value.RefreshTokenExpirationDays);        await cacheProvider.SetValueToCacheAsync(cacheKey, refreshToken, expirationTimeSpan);  
        return Result<SsoResponse>.Success(new SsoResponse(accessToken, refreshToken));    }}  
```  
  
### 4. Infrastructure Layer - ExternalAuthService 實作  
  
**檔案位置：** `src/ONEHub.Infrastructure/Services/ExternalAuthService.cs` (14-56行)  
  
**這裡是實際呼叫 `/api/auth/validate` 的地方：**  
  
```csharp  
public class ExternalAuthService : IExternalAuthService  
{  
    private readonly HttpClient httpClient;  
    public ExternalAuthService(IHttpClientFactory httpClientFactory)    {        httpClient = httpClientFactory.CreateClient(HttpClients.EXTERNAL_AUTH_CLIENT);    }  
    public async Task<Result<User>> ValidateTokenAsync(string authToken)    {        try        {            // ===== 建立 HTTP 請求到外部認證服務 =====            using var request = new HttpRequestMessage(                HttpMethod.Post,                "/api/auth/validate"  // ← 外部 endpoint            );  
            // 設定 Authorization header            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", authToken);            request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));  
            // 發送請求  
            var response = await httpClient.SendAsync(request);  
            if (!response.IsSuccessStatusCode)                return Result<User>.Failure(AuthError.InvalidToken);  
            // ===== 解析外部服務回傳的 response =====            var body = await response.Content.ReadFromJsonAsync<ExternalValidationResponse>();  
            // 檢查錯誤碼  
            if (body?.Code == 1004)                return Result<User>.Failure(AuthError.ExpiredToken);  
            if (body is null || body.Code != 0 || body.Result is null || !body.Result.IsValid)                return Result<User>.Failure(AuthError.InvalidToken);  
            // ===== 將外部使用者資料轉換為內部 User entity =====            return Result<User>.Success(new User            {                UserId = body.Result.UserId,                UserName = body.Result.Username,                Roles = body.Result.Roles is not null ? string.Join(",", body.Result.Roles) : "",                Avatar = body.Result.Avatar ?? "",                IsAdmin = body.Result.IsAdmin,                PasswordHash = body.Result.PasswordHash            });        }        catch (Exception ex)        {            await Logger.Log.ErrorAsync(LoggerUtils.GenerateMessage(ex));            return Result<User>.Failure(AuthError.InvalidToken);        }    }}  
```  
  
### 5. HttpClient 設定  
  
**檔案位置：** `src/ONEHub.Infrastructure/DependencyInjection.cs`  
  
```csharp  
// 註冊 HttpClient 並設定 base URLservices.AddHttpClient(HttpClients.EXTERNAL_AUTH_CLIENT, client =>  
{  
    var externalAuthSetting = configuration.GetSection(ExternalAuthSetting.SettingName)        .Get<ExternalAuthSetting>();  
    // Base URL 來自 appsettings.json 的 ExternalAuth:ValidationApiUrl    client.BaseAddress = new Uri(externalAuthSetting!.ValidationApiUrl);    client.Timeout = TimeSpan.FromSeconds(30);});  
```  
  
### 6. 設定檔案  
  
**檔案位置：** `src/ONEHub.WebApi/appsettings.json`  
  
```json  
{  
  "ExternalAuth": {    "ValidationApiUrl": "https://external-auth-service.com",  // 外部認證服務的 base URL    "ProxyUrl": "https://proxy-service.com"  }}  
```  
  
---  
  
## 外部 API 規格  
  
### Request  
  
```http  
POST /api/auth/validate  
Authorization: Bearer {externalAccessToken}  
Accept: application/json  
```  
  
### Expected Response  
  
**成功 (Code = 0):**  
```json  
{  
  "code": 0,  "message": "",  "result": {    "isValid": true,    "userId": 123,    "username": "john.doe",    "email": "john@example.com",    "isAdmin": true,    "passwordHash": "hashed_password",    "roles": ["Admin", "User"],    "avatar": "https://example.com/avatar.jpg",    "expiresAt": "2026-02-26T10:00:00Z",    "issuedAt": "2026-02-25T10:00:00Z"  }}  
```  
  
**Token 過期 (Code = 1004):**  
```json  
{  
  "code": 1004,  "message": "Token has expired",  "result": null}  
```  
  
**驗證失敗 (Code != 0):**  
```json  
{  
  "code": 104,  "message": "Invalid token",  "result": null}  
```  
  
### Response Model 定義  
  
```csharp  
internal record ExternalValidationResponse(  
    int Code,                        // 0 = 成功, 1004 = 過期, 其他 = 失敗  
    string Message,    ExternalValidationResult? Result);  
  
internal record ExternalValidationResult(  
    bool IsValid,    int UserId,    string Username,    string Email,    bool IsAdmin,    string PasswordHash,    List<string>? Roles,    string? Avatar,    DateTime ExpiresAt,    DateTime IssuedAt);  
```  
  
---  
  
## 架構圖解  
  
```  
Frontend (React)  
    ↓POST /api/auth/sso  
    ↓┌─────────────────────────────────────────────────────────┐  
│ ONEHub.WebApi                                           │  
│   AuthEndpoints.Sso()                                   │  
│     ├─ 從 cookie 取得 externalAuthToken                 ││     └─ 發送 SsoCommand                                  │└──────────────────────────┬──────────────────────────────┘  
                           ↓┌─────────────────────────────────────────────────────────┐  
│ ONEHub.Application                                      │  
│   SsoHandler.Handle()                                   │  
│     ├─ 呼叫 IExternalAuthService.ValidateTokenAsync()   ││     ├─ 同步使用者到 DB (IAuthRepository)                ││     ├─ 產生內部 JWT tokens (IJwtTokenService)          ││     └─ 存 refresh token 到 Redis (ICacheProvider)      │└──────────────────────────┬──────────────────────────────┘  
                           ↓┌─────────────────────────────────────────────────────────┐  
│ ONEHub.Infrastructure                                   │  
│   ExternalAuthService.ValidateTokenAsync()              │  
│     ├─ 建立 HTTP POST request                           ││     ├─ 目標: {ValidationApiUrl}/api/auth/validate      │  
│     ├─ Header: Authorization: Bearer {token}           │  
│     └─ 解析 ExternalValidationResponse                 │└──────────────────────────┬──────────────────────────────┘  
                           ↓ HTTP Request┌─────────────────────────────────────────────────────────┐  
│ 外部認證服務 (External Auth Service)                    ││   POST /api/auth/validate                               │  
│     ├─ 驗證 Bearer token                                ││     ├─ 回傳使用者資料                                    ││     └─ Response: ExternalValidationResponse            │  
└─────────────────────────────────────────────────────────┘  
```  
  
---  
  
## 依賴關係  
  
### Service Interfaces (Application Layer)  
  
1. **IExternalAuthService** - 呼叫外部認證服務  
   - `ValidateTokenAsync(string authToken)` → 呼叫 `/api/auth/validate`  
   - `RefreshTokenAsync(string refreshToken)` → 呼叫 `/api/auth/refresh`  
  
2. **IJwtTokenService** - 產生內部 JWT tokens  
   - `GenerateAccessToken(User user)`  
   - `GenerateRefreshToken()`  
  
3. **ICacheProvider** - Redis cache 操作  
   - `SetValueToCacheAsync(string key, string value, TimeSpan expiration)`  
  
4. **IAuthRepository** - 使用者資料庫操作  
   - `CreateUserAsync(CreateUserParam param)` - 同步使用者到 DB  
  
### Domain Entities  
  
**User.cs:**  
```csharp  
public class User  
{  
    public int UserId { get; set; }    public string UserName { get; set; } = string.Empty;    public string PasswordHash { get; set; } = string.Empty;    public string Avatar { get; set; } = string.Empty;    public bool IsAdmin { get; set; }    public string Roles { get; set; } = string.Empty;}  
```  
  
### Error Handling  
  
**AuthError.cs:**  
```csharp  
public static class AuthError  
{  
    public static readonly Error InvalidToken = new(104, "Invalid token.");    public static readonly Error ExpiredToken = new(106, "Token has expired.");    public static readonly Error Unauthorized = new(105, "Unauthorized access.");}  
```  
  
---  
  
## 完整時序圖  
  
```  
Frontend                   WebApi                    Application                Infrastructure              External Service  
   │                          │                          │                          │                          │   ├─ POST /api/auth/sso ────→│                          │                          │                          │   │                          ├─ Get cookies             │                          │                          │   │                          ├─ Create SsoCommand       │                          │                          │   │                          ├─ mediator.Send() ───────→│                          │                          │   │                          │                          ├─ ValidateTokenAsync() ──→│                          │   │                          │                          │                          ├─ POST /api/auth/validate →│   │                          │                          │                          │←─ ExternalValidationResponse   │                          │                          │←─ Result<User> ──────────│                          │   │                          │                          │                          │                          │   │                          │                          ├─ CreateUserAsync() ─────→│                          │   │                          │                          │←─ Result ────────────────│                          │   │                          │                          │                          │                          │   │                          │                          ├─ GenerateAccessToken()   │                          │   │                          │                          ├─ GenerateRefreshToken()  │                          │   │                          │                          ├─ SetValueToCacheAsync()  │                          │   │                          │                          │                          │                          │   │                          │←─ Result<SsoResponse> ───│                          │                          │   │                          ├─ Set cookies             │                          │                          │   │←─ { accessToken, ... } ──│                          │                          │                          │```  
  
---  
  
## 重要關鍵點  
  
1. **外部 endpoint**：`/api/auth/validate` 不在 ONEHub Admin codebase 中，而是外部認證服務提供  
  
2. **HttpClient 設定**：透過 `IHttpClientFactory` 註冊名為 `EXTERNAL_AUTH_CLIENT` 的 HttpClient，base URL 來自 `appsettings.json` 的 `ExternalAuth:ValidationApiUrl`  
  
3. **Token 流程**：  
   - 接收外部 token (from cookie)  
   - 驗證外部 token (call external `/api/auth/validate`)  
   - 產生內部 token (JWT)  
   - 回傳內部 token 給前端  
  
4. **使用者同步**：驗證成功後會嘗試將使用者資料同步到內部資料庫，但即使失敗也不影響登入流程 (graceful failure)  
  
5. **Error Handling**：  
   - Code = 0: 成功  
   - Code = 1004: Token 過期，觸發 refresh token 流程  
   - 其他 Code: 視為無效 token  
  
6. **Result Pattern**：所有操作都使用 `Result<T>` 包裝回傳值，不使用 exception 處理業務邏輯錯誤  
  
---  
  
## 檔案位置總覽  
  
| Layer          | 檔案路徑                                                                                | 說明                           |  
|----------------|----------------------------------------------------------------------------------------|--------------------------------|  
| WebApi         | `src/ONEHub.WebApi/Features/Auth/AuthEndpoints.cs`                                     | SSO endpoint 定義              |  
| WebApi         | `src/ONEHub.WebApi/Features/Auth/AuthModels.cs`                                        | Request/Response models        |  
| Application    | `src/ONEHub.Application/Features/Auth/Commands/SsoCommand.cs`                          | SsoCommand + SsoHandler        |  
| Application    | `src/ONEHub.Application/Services/IExternalAuthService.cs`                              | 外部認證服務介面               |  
| Infrastructure | `src/ONEHub.Infrastructure/Services/ExternalAuthService.cs`                            | **實際呼叫外部 API 的地方**    |  
| Infrastructure | `src/ONEHub.Infrastructure/DependencyInjection.cs`                                     | HttpClient 註冊設定            |  
| Domain         | `src/ONEHub.Domain/Entities/User.cs`                                                   | User entity 定義               |  
| Domain         | `src/ONEHub.Domain/Errors/AuthError.cs`                                                | 錯誤碼定義                     |  
| Domain         | `src/ONEHub.Domain/Repositories/IAuthRepository.cs`                                    | 使用者資料庫操作介面           |  
| Configuration  | `src/ONEHub.WebApi/appsettings.json`                                                   | 外部服務 URL 設定              |  
  
---  
  
## 總結  
  
`/api/Auth/validate` 是一個**外部認證服務**提供的 endpoint，ONEHub Admin 透過以下流程串接：  
  
1. **Frontend** 呼叫 `POST /api/auth/sso` 並帶入外部 token (from cookie)  
2. **AuthEndpoints** 接收請求並發送 `SsoCommand` 給 MediatR  
3. **SsoHandler** 呼叫 `IExternalAuthService.ValidateTokenAsync()`  
4. **ExternalAuthService** 發送 HTTP POST 請求到外部認證服務的 `/api/auth/validate`  
5. 外部服務回傳 `ExternalValidationResponse` (包含使用者資料)  
6. ONEHub 將使用者同步到內部資料庫  
7. ONEHub 產生內部 JWT tokens  
8. 回傳內部 tokens 給前端  
  
**核心設計理念：**  
- 採用 Clean Architecture 分層  
- 使用 MediatR CQRS pattern  
- 遵循 Repository pattern  
- 套用 Result pattern 而非 exception handling  
- HttpClient 透過 DI 注入並設定外部服務 base URL  
  
---  
  
## 如何從 ExternalAuthService.cs 推導出 appsettings.json 設定  
  
### 完整推導步驟  
  
#### 步驟 1：觀察 ExternalAuthService 的建構函數  
  
**檔案：** `src/ONEHub.Infrastructure/Services/ExternalAuthService.cs:12`  
  
```csharp  
public class ExternalAuthService(HttpClient httpClient) : IExternalAuthService  
{  
    public async Task<Result<User>> ValidateTokenAsync(string authToken)    {        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/auth/validate");        // ...        var response = await httpClient.SendAsync(request);    }}  
```  
  
**關鍵觀察：**  
1. ✅ Constructor 接收 `HttpClient httpClient` 參數（Primary Constructor 語法）  
2. ✅ 使用 `httpClient.SendAsync()` 發送請求  
3. ✅ 請求路徑是 `/api/auth/validate`（**相對路徑**，表示需要有 BaseAddress）  
  
**推導：** 既然是 DI 注入 HttpClient，必定在某處有 `AddHttpClient` 註冊。  
  
---  
  
#### 步驟 2：尋找 DI 註冊位置  
  
**搜尋關鍵字：** `AddHttpClient` + `ExternalAuthService`  
  
**找到檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:41-59`  
  
```csharp  
private static void AddExternalAuthHttpClient(IServiceCollection services)  
{  
    services.AddHttpClient<IExternalAuthService, ExternalAuthService>((sp, client) =>        {            var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;            ArgumentNullException.ThrowIfNull(settings);            client.BaseAddress = new Uri(settings.Host);  // ← 關鍵！BaseAddress 來自 settings.Host            client.Timeout = TimeSpan.FromSeconds(settings.TimeoutSeconds);        })        .ConfigurePrimaryHttpMessageHandler(sp =>        {            var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;            return ConfigureProxyHandler(settings.ProxyUrl);        })        .AddPolicyHandler((serviceProvider, _) => CreateRetryPolicy(            serviceProvider.GetRequiredService<ILogger>(),            retryCount: 3,            serviceName: "ExternalAuth"));}  
```  
  
**關鍵觀察：**  
1. ✅ 使用 `AddHttpClient<IExternalAuthService, ExternalAuthService>` 註冊服務  
2. ✅ 從 DI 取得 `IOptions<ExternalAuthSetting>` 設定物件  
3. ✅ **`client.BaseAddress = new Uri(settings.Host)`** ← 這裡設定 base URL！  
4. ✅ 也設定了 Timeout 和 ProxyUrl  
  
**推導：** BaseAddress 來自 `ExternalAuthSetting.Host` 屬性。  
  
---  
  
#### 步驟 3：找到 ExternalAuthSetting 的定義  
  
**檔案：** `src/ONEHub.Domain/Settings/ExternalAuthSetting.cs`  
  
```csharp  
namespace ONEHub.Domain.Settings;  
  
public class ExternalAuthSetting  
{  
    public const string SettingName = "ExternalAuth";  // ← 關鍵！設定區段名稱  
  
    public required string Host { get; set; }  // ← BaseAddress 對應到這裡  
  
    public string? ProxyUrl { get; set; }  
    public int TimeoutSeconds { get; set; } = 30;}  
```  
  
**關鍵觀察：**  
1. ✅ `SettingName = "ExternalAuth"` → 這是 appsettings.json 中的**區段名稱**  
2. ✅ `Host` 屬性 → 對應到 `client.BaseAddress`  
3. ✅ `ProxyUrl` 和 `TimeoutSeconds` 也是可設定的屬性  
  
**推導：** 需要在 appsettings.json 中找到名為 `"ExternalAuth"` 的區段。  
  
---  
  
#### 步驟 4：找到 Options 註冊位置  
  
**檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:27`  
  
```csharp  
public static IServiceCollection AddInfrastructure(this IServiceCollection services, IConfiguration configuration)  
{  
    services.AddSingleton<ILogger, Logger>();  
    services.Configure<ExternalAuthSetting>(configuration.GetSection(ExternalAuthSetting.SettingName));    // ↑ 這裡註冊 Options，會讀取 configuration 的 "ExternalAuth" 區段  
  
    // ...    AddExternalAuthHttpClient(services);    // ...}  
```  
  
**關鍵觀察：**  
1. ✅ `configuration.GetSection(ExternalAuthSetting.SettingName)`  
2. ✅ 展開後就是 `configuration.GetSection("ExternalAuth")`  
3. ✅ .NET Options Pattern 會自動將 JSON 區段綁定到 `ExternalAuthSetting` 類別  
  
**推導：** appsettings.json 必須有 `"ExternalAuth"` 區段，且屬性名稱要對應 `ExternalAuthSetting` 類別的屬性。  
  
---  
  
#### 步驟 5：查看 appsettings.json 實際設定  
  
**檔案：** `src/ONEHub.WebApi/appsettings.SIT.json:48-52`  
  
```json  
{  
  "ExternalAuth": {    "Host": "https://external-auth-service.com",  // ← 對應 ExternalAuthSetting.Host (BaseAddress)    "ProxyUrl": "",                                // ← 對應 ExternalAuthSetting.ProxyUrl    "TimeoutSeconds": 30                           // ← 對應 ExternalAuthSetting.TimeoutSeconds  }}  
```  
  
**完整對應關係：**  
  
| appsettings.json | ExternalAuthSetting 屬性 | 用途 |  
|------------------|--------------------------|------|  
| `ExternalAuth`   | `SettingName = "ExternalAuth"` | 區段名稱 |  
| `Host`           | `Host { get; set; }`     | HttpClient.BaseAddress |  
| `ProxyUrl`       | `ProxyUrl { get; set; }` | HTTP Proxy 設定 |  
| `TimeoutSeconds` | `TimeoutSeconds { get; set; }` | HttpClient.Timeout |  
  
---  
  
### 完整的資料流向圖  
  
```  
appsettings.json  
  └─ ExternalAuth.Host = "https://external-auth-service.com"       ↓ (Configuration binding)  IConfiguration.GetSection("ExternalAuth")       ↓ (Options Pattern)  IOptions<ExternalAuthSetting>.Value.Host       ↓ (DI 注入到 AddHttpClient 設定)  
  client.BaseAddress = new Uri(settings.Host)       ↓ (HttpClient 注入到 ExternalAuthService)  ExternalAuthService(HttpClient httpClient)       ↓ (相對路徑會加上 BaseAddress)  httpClient.SendAsync(new HttpRequestMessage(HttpMethod.Post, "/api/auth/validate"))       ↓ (實際請求)  
  https://external-auth-service.com/api/auth/validate```  
  
---  
  
### 為什麼屬性名是 "Host" 而不是 "ValidationApiUrl"？  
  
**原因：**  
1. 這個 HttpClient 不只用於 `/api/auth/validate`，還用於 `/api/auth/refresh`（見 `ExternalAuthService.RefreshTokenAsync()`）  
2. 命名為 `Host` 更通用，代表整個外部認證服務的 base URL  
3. 具體的 API path（`/api/auth/validate`, `/api/auth/refresh`）寫在 ExternalAuthService 的各個方法中  
  
**證據：** `ExternalAuthService.cs:58-80`  
  
```csharp  
public async Task<Result<string>> RefreshTokenAsync(string refreshToken)  
{  
    using var request = new HttpRequestMessage(HttpMethod.Post, "/api/auth/refresh");    // ↑ 另一個 endpoint，共用同一個 HttpClient (同一個 BaseAddress)    // ...}  
```  
  
---  
  
### 推導檢查清單  
  
當你看到任何 Service 注入 `HttpClient` 時，可以按照以下步驟推導設定：  
  
1. ✅ **Constructor 檢查** → 是否接收 `HttpClient` 參數？  
2. ✅ **DI 註冊搜尋** → 搜尋 `AddHttpClient<TInterface, TImplementation>`  
3. ✅ **Options 物件** → 註冊時使用哪個 Setting 類別？（`IOptions<T>`）  
4. ✅ **Setting 定義** → 找到 Setting 類別，查看 `SettingName` 常數  
5. ✅ **Options 註冊** → 搜尋 `Configure<TSettings>(configuration.GetSection(...))`  
6. ✅ **appsettings.json** → 找到對應區段名稱和屬性  
  
---  
  
### 其他環境的設定檔案  
  
專案中有多個環境的 appsettings：  
  
- `appsettings.json` (預設)  
- `appsettings.Development.json`  
- `appsettings.SIT.json` ← 你看到的  
- `appsettings.UAT.json`  
- `appsettings.STAG.json`  
- `appsettings.PROD.json`  
- `appsettings.DR.json`  
- `appsettings.LOCAL.json`  
  
每個環境的 `ExternalAuth.Host` 可能指向不同的外部認證服務 URL。  
  
---  
  
## .NET Core Configuration 系統：從 appsettings.json 到 ExternalAuthService  
  
### 完整生命週期流程  
  
很多人會問：**ExternalAuthService 是怎麼拿到 appsettings.json 的值的？**  
  
讓我們從應用程式啟動開始，追蹤整個 Configuration 和 Options Pattern 的運作流程。  
  
---  
  
### 階段 1️⃣：應用程式啟動 - 載入 appsettings.json  
  
**檔案：** `src/ONEHub.WebApi/Program.cs:5`  
  
```csharp  
var builder = WebApplication.CreateBuilder(args);  
```  
  
**背後發生的事：**  
  
`WebApplication.CreateBuilder(args)` 會自動執行以下步驟：  
  
1. ✅ **尋找 appsettings.json** 在應用程式根目錄  
2. ✅ **載入基礎設定** 從 `appsettings.json`  
3. ✅ **覆蓋環境設定** 從 `appsettings.{Environment}.json`  
   - 環境名稱來自環境變數 `ASPNETCORE_ENVIRONMENT`（Development, SIT, UAT, Production 等）  
4. ✅ **建立 IConfiguration** 物件，包含所有合併後的設定  
  
**載入順序（後者覆蓋前者）：**  
```  
appsettings.json  
    ↓ (合併)  
appsettings.{Environment}.json  
    ↓ (合併)  
環境變數  
    ↓ (合併)  
命令列參數  
    ↓最終的 IConfiguration```  
  
**範例：**  
```  
appsettings.json → "Host": "https://default.com"  
appsettings.SIT.json → "Host": "https://sit.external-auth.com"  ← 在 SIT 環境會使用這個  
```  
  
---  
  
### 階段 2️⃣：註冊 Configuration 到 DI 容器  
  
**檔案：** `src/ONEHub.WebApi/Program.cs:8`  
  
```csharp  
builder.Services.AddDependencyInjection(builder.Configuration);  
//                                      ↑ 將 IConfiguration 傳入  
```  
  
**檔案：** `src/ONEHub.WebApi/Startup/DependencyInjection.cs:12-24`  
  
```csharp  
public static IServiceCollection AddDependencyInjection(  
    this IServiceCollection services,    IConfiguration configuration)  // ← 接收 IConfiguration{  
    // 註冊其他 Settings    services.Configure<AppSetting>(configuration.GetSection(AppSetting.SettingName));    services.Configure<JwtSetting>(configuration.GetSection(JwtSetting.SettingName));    // ... 更多 Settings  
    services        .AddApplication()        .AddInfrastructure(configuration);  // ← 傳給 Infrastructure layer    //                  ↑ 繼續往下傳  
  
    return services;}  
```  
  
**關鍵方法：** `configuration.GetSection(sectionName)`  
  
這個方法會：  
- 從 IConfiguration 中取得指定名稱的區段（例如 `"ExternalAuth"`）  
- 回傳 `IConfigurationSection` 物件  
- 用於 Options Pattern 的綁定  
  
---  
  
### 階段 3️⃣：Infrastructure Layer - 註冊 ExternalAuthSetting  
  
**檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:23-31`  
  
```csharp  
public static IServiceCollection AddInfrastructure(  
    this IServiceCollection services,    IConfiguration configuration)  // ← 接收從上層傳來的 IConfiguration{  
    services.AddSingleton<ILogger, Logger>();  
    // ===== 關鍵！註冊 ExternalAuthSetting 到 Options Pattern =====    services.Configure<ExternalAuthSetting>(        configuration.GetSection(ExternalAuthSetting.SettingName)        // ↑ ExternalAuthSetting.SettingName = "ExternalAuth"        // ↑ 等同於 configuration.GetSection("ExternalAuth")    );  
    services.Configure<InternalTriggerJobSetting>(...);    services.Configure<RefreshCacheShortLinkSetting>(...);  
    AddExternalAuthHttpClient(services);  // ← 接下來在這裡使用 Options    // ...}  
```  
  
**Options Pattern 綁定過程：**  
  
`services.Configure<ExternalAuthSetting>(configuration.GetSection("ExternalAuth"))` 會：  
  
1. ✅ 從 IConfiguration 取得 `"ExternalAuth"` 區段  
2. ✅ 將 JSON 屬性名稱對應到 `ExternalAuthSetting` 類別的屬性名稱（不區分大小寫）  
3. ✅ 自動進行型別轉換（string → string, int → int）  
4. ✅ 註冊 `IOptions<ExternalAuthSetting>` 到 DI 容器  
  
**JSON 到 C# 類別的綁定：**  
  
```json  
{  
  "ExternalAuth": {           ← configuration.GetSection("ExternalAuth")    "Host": "...",            ← ExternalAuthSetting.Host    "ProxyUrl": "...",        ← ExternalAuthSetting.ProxyUrl    "TimeoutSeconds": 30      ← ExternalAuthSetting.TimeoutSeconds  }}  
```  
  
```csharp  
public class ExternalAuthSetting  
{  
    public required string Host { get; set; }        // ← 綁定 "Host"    public string? ProxyUrl { get; set; }            // ← 綁定 "ProxyUrl"    public int TimeoutSeconds { get; set; } = 30;    // ← 綁定 "TimeoutSeconds"}  
```  
  
---  
  
### 階段 4️⃣：註冊 HttpClient - 使用 Options 取得設定值  
  
**檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:41-59`  
  
```csharp  
private static void AddExternalAuthHttpClient(IServiceCollection services)  
{  
    services.AddHttpClient<IExternalAuthService, ExternalAuthService>((sp, client) =>        {            // ===== 從 DI 容器取得 ExternalAuthSetting =====            var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;            //             ↑                      ↑                                ↑            //             DI 容器               Options<T> 包裝器                .Value 取得實際物件  
  
            ArgumentNullException.ThrowIfNull(settings);  
            // ===== 使用設定值設定 HttpClient =====            client.BaseAddress = new Uri(settings.Host);  // ← 從 appsettings.json 來的值！  
            client.Timeout = TimeSpan.FromSeconds(settings.TimeoutSeconds);        })        .ConfigurePrimaryHttpMessageHandler(sp =>        {            var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;            return ConfigureProxyHandler(settings.ProxyUrl);  // ← 也從 appsettings.json 來的值  
        })        .AddPolicyHandler(...);}  
```  
  
**關鍵說明：**  
  
1. **`sp` (IServiceProvider)**：DI 容器的服務提供者  
2. **`GetRequiredService<IOptions<ExternalAuthSetting>>()`**：從 DI 取得 Options 包裝器  
3. **`.Value`**：取得實際的 `ExternalAuthSetting` 物件（已綁定 JSON 值）  
4. **`settings.Host`**：這就是 appsettings.json 中 `ExternalAuth.Host` 的值！  
  
**這個 HttpClient 設定會在每次建立 ExternalAuthService 時執行。**  
  
---  
  
### 階段 5️⃣：ExternalAuthService 接收設定好的 HttpClient  
  
**檔案：** `src/ONEHub.Infrastructure/Services/ExternalAuthService.cs:12`  
  
```csharp  
public class ExternalAuthService(HttpClient httpClient) : IExternalAuthService  
{  
    // ↑ 這個 httpClient 已經由 AddHttpClient 設定好 BaseAddress 和 Timeout 了！  
  
    public async Task<Result<User>> ValidateTokenAsync(string authToken)    {        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/auth/validate");        //                                                            ↑ 相對路徑  
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", authToken);  
        var response = await httpClient.SendAsync(request);        //                   ↑ 實際請求：{BaseAddress}/api/auth/validate  
        //                   ↑ 例如：https://sit.external-auth.com/api/auth/validate  
  
        // ...    }}  
```  
  
**關鍵：**  
- ExternalAuthService **不需要知道** BaseAddress 是什麼  
- HttpClient 已經在 DI 註冊時設定好 BaseAddress（來自 appsettings.json）  
- 只需要提供相對路徑 `/api/auth/validate`  
- HttpClient 會自動組合成完整 URL  
  
---  
  
### 完整資料流向圖  
  
```  
┌─────────────────────────────────────────────────────────────────────┐  
│ 1️⃣ 應用程式啟動                                                      ││    WebApplication.CreateBuilder(args)                               │  
│      ├─ 讀取 appsettings.json                                        ││      ├─ 讀取 appsettings.{Environment}.json                          ││      └─ 建立 IConfiguration                                          ││           └─ 包含所有設定值                                           │└──────────────────────────┬──────────────────────────────────────────┘  
                           ↓┌─────────────────────────────────────────────────────────────────────┐  
│ 2️⃣ 傳遞 IConfiguration 到 DI 註冊                                    ││    builder.Services.AddDependencyInjection(builder.Configuration)   │  
│      └─ AddInfrastructure(configuration)                            │  
└──────────────────────────┬──────────────────────────────────────────┘  
                           ↓┌─────────────────────────────────────────────────────────────────────┐  
│ 3️⃣ Options Pattern 綁定                                              ││    services.Configure<ExternalAuthSetting>(                         │  
│        configuration.GetSection("ExternalAuth")                     │  
│    )                                                                │  
│    ├─ 從 IConfiguration 取得 "ExternalAuth" 區段                     ││    ├─ JSON 屬性綁定到 ExternalAuthSetting 類別屬性                    ││    └─ 註冊 IOptions<ExternalAuthSetting> 到 DI 容器                  │└──────────────────────────┬──────────────────────────────────────────┘  
                           ↓┌─────────────────────────────────────────────────────────────────────┐  
│ 4️⃣ HttpClient 註冊 - 從 Options 取得設定值                            ││    AddHttpClient<IExternalAuthService, ExternalAuthService>(        │  
│        (sp, client) => {                                            │  
│            var settings = sp.GetRequiredService<                    │  
│                IOptions<ExternalAuthSetting>                        │  
│            >().Value;  ← 從 DI 取得已綁定的設定物件                   ││                                                                     │  
│            client.BaseAddress = new Uri(settings.Host);             │  
│            client.Timeout = TimeSpan.FromSeconds(                   │  
│                settings.TimeoutSeconds                              │  
│            );                                                       │  
│        }                                                            │  
│    )                                                                │  
└──────────────────────────┬──────────────────────────────────────────┘  
                           ↓┌─────────────────────────────────────────────────────────────────────┐  
│ 5️⃣ ExternalAuthService 建構                                          ││    當有人需要 IExternalAuthService 時：                               ││      ├─ DI 容器建立 ExternalAuthService 實例                          ││      ├─ 注入已設定好的 HttpClient                                     ││      │    └─ BaseAddress = "https://sit.external-auth.com"          │  
│      │    └─ Timeout = 30 秒                                         ││      └─ ExternalAuthService(httpClient)                             │  
└──────────────────────────┬──────────────────────────────────────────┘  
                           ↓┌─────────────────────────────────────────────────────────────────────┐  
│ 6️⃣ 使用時 - 發送 HTTP 請求                                            ││    ExternalAuthService.ValidateTokenAsync(token)                    │  
│      └─ httpClient.SendAsync("/api/auth/validate")                 │  
│           └─ 實際 URL：                                              ││               https://sit.external-auth.com/api/auth/validate       │  
└─────────────────────────────────────────────────────────────────────┘  
```  
  
---  
  
### 關鍵設計模式  
  
#### 1. **Configuration Builder Pattern**  
- `WebApplication.CreateBuilder(args)` 自動載入設定檔  
- 支援多層覆蓋（appsettings.json → appsettings.{Env}.json → 環境變數）  
  
#### 2. **Options Pattern**  
- `services.Configure<T>(IConfigurationSection)` 將 JSON 綁定到強型別類別  
- `IOptions<T>` 提供執行時期存取設定值  
- 支援設定變更通知（使用 `IOptionsMonitor<T>`）  
  
#### 3. **Dependency Injection**  
- 所有服務透過建構函數注入依賴  
- HttpClient 透過 `AddHttpClient<TInterface, TImplementation>` 註冊  
- Service Provider (`sp`) 提供執行時期解析  
  
#### 4. **Typed HttpClient Pattern**  
- 每個 Service 有自己專屬的 HttpClient 實例  
- 在註冊時設定 BaseAddress、Timeout、Retry Policy 等  
- Service 不需要知道設定細節，只需要使用注入的 HttpClient  
  
---  
  
### 實際範例：SIT 環境的值傳遞  
  
假設在 SIT 環境執行應用程式：  
  
1. **appsettings.SIT.json:**  
```json  
{  
  "ExternalAuth": {    "Host": "https://sit.external-auth.com",    "ProxyUrl": "https://proxy.sit.com",    "TimeoutSeconds": 30  }}  
```  
  
2. **IConfiguration 載入:**  
```  
IConfiguration["ExternalAuth:Host"] = "https://sit.external-auth.com"  
IConfiguration["ExternalAuth:ProxyUrl"] = "https://proxy.sit.com"  
IConfiguration["ExternalAuth:TimeoutSeconds"] = "30"  
```  
  
3. **Options 綁定:**  
```csharp  
ExternalAuthSetting settings = new ExternalAuthSetting  
{  
    Host = "https://sit.external-auth.com",       // ← 從 IConfiguration 綁定  
    ProxyUrl = "https://proxy.sit.com",            // ← 從 IConfiguration 綁定  
    TimeoutSeconds = 30                            // ← 從 IConfiguration 綁定（自動轉型 string → int）  
};  
```  
  
4. **HttpClient 設定:**  
```csharp  
HttpClient client = new HttpClient  
{  
    BaseAddress = new Uri("https://sit.external-auth.com"),  // ← settings.Host    Timeout = TimeSpan.FromSeconds(30)                        // ← settings.TimeoutSeconds};  
```  
  
5. **發送請求:**  
```csharp  
// 程式碼中的相對路徑  
var request = new HttpRequestMessage(HttpMethod.Post, "/api/auth/validate");  
  
// 實際請求的完整 URL// BaseAddress + 相對路徑 = https://sit.external-auth.com/api/auth/validatevar response = await httpClient.SendAsync(request);  
```  
  
---  
  
### 為什麼這樣設計？  
  
#### ✅ 優點  
  
1. **環境隔離**：不同環境（Dev, SIT, UAT, Prod）可以有不同的設定值  
2. **強型別**：使用 C# 類別而非字串索引，編譯時期檢查  
3. **關注點分離**：Service 不需要知道設定來自哪裡  
4. **可測試性**：可以輕易 mock `IOptions<T>` 進行單元測試  
5. **集中管理**：所有設定在 appsettings.json 中統一管理  
6. **安全性**：敏感設定可以透過環境變數或 Secret Manager 覆蓋，不需要寫在程式碼中  
  
#### 🔒 最佳實踐  
  
1. **Never hardcode URLs**：永遠不要在程式碼中寫死 URL  
2. **Use Options Pattern**：使用強型別設定類別  
3. **Environment-specific settings**：不同環境使用不同設定檔  
4. **Validate settings**：在 Startup 時驗證必要設定（`ArgumentNullException.ThrowIfNull`）  
5. **Use Typed HttpClient**：讓每個 Service 有專屬的 HttpClient 設定  
  
---  
  
### 疑難排解  
  
#### 問題 1：設定值沒有被讀取到  
  
**可能原因：**  
- appsettings.json 中的區段名稱不匹配（大小寫敏感）  
- 屬性名稱拼錯  
- appsettings.{Environment}.json 沒有被載入（檢查 `ASPNETCORE_ENVIRONMENT` 環境變數）  
  
**除錯方法：**  
```csharp  
var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;  
Console.WriteLine($"Host: {settings.Host}");  // 輸出設定值檢查  
```  
  
#### 問題 2：設定值是 null 或預設值  
  
**可能原因：**  
- JSON 檔案格式錯誤  
- 屬性標記為 `required` 但 JSON 中沒有提供  
  
**解決方法：**  
```csharp  
var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;  
ArgumentNullException.ThrowIfNull(settings);  // ← 在啟動時就驗證  
ArgumentNullException.ThrowIfNull(settings.Host);  
```  
  
#### 問題 3：HttpClient BaseAddress 沒有生效  
  
**可能原因：**  
- 在程式碼中使用了完整 URL 而非相對路徑  
- BaseAddress 格式錯誤（需要以 `/` 結尾，或相對路徑需以 `/` 開頭）  
  
**正確用法：**  
```csharp  
// ✅ 正確  
client.BaseAddress = new Uri("https://example.com");  
new HttpRequestMessage(HttpMethod.Post, "/api/auth/validate");  
  
// ❌ 錯誤（會忽略 BaseAddress）  
new HttpRequestMessage(HttpMethod.Post, "https://example.com/api/auth/validate");  
```  
  
---  
  
### 總結  
  
**ExternalAuthService 如何拿到 appsettings.json 的值？**  
  
1. ✅ `WebApplication.CreateBuilder(args)` 自動載入 appsettings.json  
2. ✅ `services.Configure<ExternalAuthSetting>()` 將 JSON 綁定到強型別類別  
3. ✅ `AddHttpClient` 設定時透過 `IOptions<T>` 取得設定值  
4. ✅ HttpClient 在建立時已設定好 BaseAddress  
5. ✅ ExternalAuthService 注入已設定好的 HttpClient  
6. ✅ 使用相對路徑發送請求，HttpClient 自動組合完整 URL  
  
**這就是 .NET Core Configuration 系統 + Options Pattern + Typed HttpClient 的完整運作流程！** 🎉  
  
---  
  
## ProxyUrl 的使用位置追蹤  
  
### 問題：如何追蹤 ProxyUrl 在程式碼中的使用？  
  
當你看到 `appsettings.DR.json` 中的 ProxyUrl 設定：  
```json  
{  
  "ExternalAuth": {    "Host": "https://onehub-adminweb.12bet-prod.oneotherops.net",    "ProxyUrl": "http://lisasqd.nebula.prod:8801",    "TimeoutSeconds": 30  }}  
```  
  
你可以透過以下步驟追蹤它在程式碼中的使用。  
  
---  
  
### 追蹤步驟  
  
#### 步驟 1：找到 Setting 類別定義  
  
**檔案：** `src/ONEHub.Domain/Settings/ExternalAuthSetting.cs`  
  
```csharp  
public class ExternalAuthSetting  
{  
    public const string SettingName = "ExternalAuth";    public required string Host { get; set; }    public string? ProxyUrl { get; set; }  // ← ProxyUrl 屬性定義  
    public int TimeoutSeconds { get; set; } = 30;}  
```  
  
**其他也有 ProxyUrl 的 Setting 類別：**  
- `InternalTriggerJobSetting.cs`  
- `RefreshCacheShortLinkSetting.cs`  
- `GSheetsSettings.cs`  
  
---  
  
#### 步驟 2：搜尋 ProxyUrl 的使用  
  
使用 grep 搜尋 ProxyUrl：  
```bash  
# 在 src 目錄下搜尋所有使用 ProxyUrl 的地方  
grep -r "ProxyUrl" src/  
```  
  
或在 IDE 中：  
- 在 `ExternalAuthSetting.cs` 中右鍵點擊 `ProxyUrl` 屬性  
- 選擇 "Find Usages" 或 "Find All References"  
  
---  
  
#### 步驟 3：找到 ProxyUrl 的實際使用位置  
  
### 使用位置 1：ConfigureProxyHandler 方法  
  
**檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:101-110`  
  
```csharp  
private static HttpClientHandler ConfigureProxyHandler(string? proxyUrl)  
{  
    var handler = new HttpClientHandler();  
    // ===== 關鍵邏輯：如果有設定 ProxyUrl，就設定 HTTP Proxy =====    if (!string.IsNullOrEmpty(proxyUrl))    {        handler.Proxy = new WebProxy(proxyUrl);  // ← 使用 proxyUrl 建立 WebProxy        handler.UseProxy = true;                 // ← 啟用 proxy    }  
    return handler;}  
```  
  
**功能說明：**  
- 如果 `proxyUrl` 有值，建立 `WebProxy` 物件並設定到 `HttpClientHandler`  
- 如果 `proxyUrl` 是空的，則不使用 proxy（直連）  
  
---  
  
### 使用位置 2：AddExternalAuthHttpClient  
  
**檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:41-59`  
  
```csharp  
private static void AddExternalAuthHttpClient(IServiceCollection services)  
{  
    services.AddHttpClient<IExternalAuthService, ExternalAuthService>((sp, client) =>        {            var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;            ArgumentNullException.ThrowIfNull(settings);            client.BaseAddress = new Uri(settings.Host);            client.Timeout = TimeSpan.FromSeconds(settings.TimeoutSeconds);        })        .ConfigurePrimaryHttpMessageHandler(sp =>  // ← 設定 HTTP Message Handler        {            var settings = sp.GetRequiredService<IOptions<ExternalAuthSetting>>().Value;            return ConfigureProxyHandler(settings.ProxyUrl);  // ← 傳入 ProxyUrl        })        .AddPolicyHandler((serviceProvider, _) => CreateRetryPolicy(            serviceProvider.GetRequiredService<ILogger>(),            retryCount: 3,            serviceName: "ExternalAuth"));}  
```  
  
**流程說明：**  
1. ✅ 從 DI 取得 `ExternalAuthSetting` 設定物件  
2. ✅ 透過 `ConfigurePrimaryHttpMessageHandler` 設定 HTTP Message Handler  
3. ✅ 呼叫 `ConfigureProxyHandler(settings.ProxyUrl)` 建立帶有 proxy 的 handler  
4. ✅ 如果 `ProxyUrl` 有設定，所有透過這個 HttpClient 的請求都會經過 proxy  
  
---  
  
### 使用位置 3：AddTriggerJobHttpClient  
  
**檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:61-79`  
  
```csharp  
private static void AddTriggerJobHttpClient(IServiceCollection services)  
{  
    services.AddHttpClient<ITriggerJobService, TriggerJobService>((sp, client) =>        {            var settings = sp.GetRequiredService<IOptions<InternalTriggerJobSetting>>().Value;            ArgumentNullException.ThrowIfNull(settings);            client.BaseAddress = new Uri(settings.Host);            client.Timeout = TimeSpan.FromSeconds(settings.TimeoutSeconds);        })        .ConfigurePrimaryHttpMessageHandler(sp =>        {            var settings = sp.GetRequiredService<IOptions<InternalTriggerJobSetting>>().Value;            return ConfigureProxyHandler(settings.ProxyUrl);  // ← 也使用 ProxyUrl        })        .AddPolicyHandler(...);}  
```  
  
**對應的 appsettings.json 區段：**  
```json  
{  
  "InternalTriggerJob": {    "Host": "...",    "ProxyUrl": "",    "TimeoutSeconds": 30  }}  
```  
  
---  
  
### 使用位置 4：AddRefreshCacheShortLinkHttpClient  
  
**檔案：** `src/ONEHub.Infrastructure/DependencyInjection.cs:81-99`  
  
```csharp  
private static void AddRefreshCacheShortLinkHttpClient(IServiceCollection services)  
{  
    services.AddHttpClient<IRefreshCacheShortLinkService, RefreshCacheShortLinkService>((sp, client) =>        {            var settings = sp.GetRequiredService<IOptions<RefreshCacheShortLinkSetting>>().Value;            ArgumentNullException.ThrowIfNull(settings);            client.BaseAddress = new Uri(settings.Host);            client.Timeout = TimeSpan.FromSeconds(settings.TimeoutSeconds);        })        .ConfigurePrimaryHttpMessageHandler(sp =>        {            var settings = sp.GetRequiredService<IOptions<RefreshCacheShortLinkSetting>>().Value;            return ConfigureProxyHandler(settings.ProxyUrl);  // ← 也使用 ProxyUrl        })        .AddPolicyHandler(...);}  
```  
  
**對應的 appsettings.json 區段：**  
```json  
{  
  "RefreshCacheShortLink": {    "Host": "...",    "ProxyUrl": "",    "TimeoutSeconds": 30  }}  
```  
  
---  
  
### 使用位置 5：GSheetsServiceInstaller  
  
**檔案：** `src/ONEHub.Infrastructure/Configurations/GSheetsServiceInstaller.cs:84-88`  
  
```csharp  
services.AddSingleton<IGSheetsService>(_ =>  
{  
    // ... 其他設定  
  
    // ===== 為 Google Sheets API 設定 proxy =====    var proxy = !string.IsNullOrEmpty(gSheetsSettings.ProxyUrl)        ? new WebProxy(gSheetsSettings.ProxyUrl)  // ← 使用 ProxyUrl        : null;  
    var httpClientFactory = new CustomHttpClientFactory(proxy, gSheetsSettings.TimeoutSeconds);  
    credential = credential.CreateWithHttpClientFactory(httpClientFactory);  
    // ...});  
```  
  
**對應的 appsettings.json 區段：**  
```json  
{  
  "GSheets": {    "CredentialPath": "...",    "ProxyUrl": "",    "TimeoutSeconds": 30  }}  
```  
  
---  
  
## 完整的 ProxyUrl 流向  
  
### ExternalAuthService 的 Proxy 流向  
  
```  
appsettings.DR.json  
  └─ ExternalAuth.ProxyUrl = "http://lisasqd.nebula.prod:8801"       ↓ (Configuration binding)  IConfiguration.GetSection("ExternalAuth")       ↓ (Options Pattern)  IOptions<ExternalAuthSetting>.Value.ProxyUrl       ↓ (AddHttpClient 設定)  
  ConfigurePrimaryHttpMessageHandler(sp => {      return ConfigureProxyHandler(settings.ProxyUrl)  })       ↓ (建立 HttpClientHandler)  handler.Proxy = new WebProxy("http://lisasqd.nebula.prod:8801")  handler.UseProxy = true       ↓ (注入到 Service)  ExternalAuthService(HttpClient httpClient)       ↓ (發送 HTTP 請求)  
  所有請求都會經過 proxy: http://lisasqd.nebula.prod:8801       ↓  proxy 轉發到目標 URL```  
  
---  
  
## ProxyUrl 的作用  
  
### 什麼是 HTTP Proxy？  
  
HTTP Proxy 是一個中間伺服器，所有 HTTP 請求會先發送到 proxy，再由 proxy 轉發到目標伺服器。  
  
**使用場景：**  
1. **網路隔離環境**：內部網路無法直接存取外部網路，需要透過 proxy 存取  
2. **企業網路政策**：公司要求所有外部請求都要經過 proxy 進行監控或過濾  
3. **地理位置限制**：透過特定地區的 proxy 存取服務  
4. **負載均衡**：透過 proxy 分散請求到不同的後端伺服器  
  
### 為什麼 DR 環境需要 Proxy？  
  
根據你的設定：  
```json  
{  
  "ExternalAuth": {    "Host": "https://onehub-adminweb.12bet-prod.oneotherops.net",    "ProxyUrl": "http://lisasqd.nebula.prod:8801"  }}  
```  
  
**可能的原因：**  
1. ✅ **生產環境網路隔離**：DR (Disaster Recovery) 環境位於內部網路，無法直接存取外部認證服務  
2. ✅ **安全政策要求**：所有對外請求必須經過 proxy 進行流量監控和安全檢查  
3. ✅ **網路拓撲限制**：DR 環境和認證服務之間有防火牆，只能透過特定 proxy 通訊  
  
---  
  
## 如何驗證 ProxyUrl 是否正確設定？  
  
### 方法 1：檢查日誌  
  
當 HttpClient 發送請求時，如果有設定 proxy，可以在日誌中看到：  
  
```csharp  
// 在 ExternalAuthService 中加入日誌（僅供除錯）  
var response = await httpClient.SendAsync(request);  
await Logger.Log.InfoAsync($"Request sent via proxy: {response.RequestMessage?.RequestUri}");  
```  
  
### 方法 2：檢查網路連線  
  
在應用程式所在的伺服器上測試：  
  
```bash  
# 測試是否可以直連目標 URL（預期失敗）  
curl https://onehub-adminweb.12bet-prod.oneotherops.net/api/auth/validate  
  
# 測試透過 proxy 連線（預期成功）  
curl -x http://lisasqd.nebula.prod:8801 https://onehub-adminweb.12bet-prod.oneotherops.net/api/auth/validate  
```  
  
### 方法 3：臨時移除 ProxyUrl 測試  
  
將 `appsettings.DR.json` 中的 `ProxyUrl` 設為空字串：  
```json  
{  
  "ExternalAuth": {    "ProxyUrl": ""  }}  
```  
  
重新啟動應用程式，如果無法連線到外部認證服務，就證明確實需要 proxy。  
  
---  
  
## 總結：ProxyUrl 追蹤清單  
  
當你想追蹤任何設定值（包括 ProxyUrl）在程式碼中的使用，按照以下步驟：  
  
1. ✅ **找到 Setting 類別** → 定義屬性的地方（`ExternalAuthSetting.cs`）  
2. ✅ **搜尋屬性名稱** → 使用 grep 或 IDE 的 "Find Usages" 功能  
3. ✅ **追蹤 Options 綁定** → 在 `DependencyInjection.cs` 中找到 `Configure<T>()` 註冊  
4. ✅ **找到實際使用位置** → 在 `AddHttpClient` 或其他服務註冊中使用 `IOptions<T>`  
5. ✅ **理解業務邏輯** → 了解設定值如何影響應用程式行為  
  
**ProxyUrl 的使用位置總覽：**  
  
| 使用位置 | 檔案路徑 | 用途 |  
|---------|---------|------|  
| ConfigureProxyHandler | `Infrastructure/DependencyInjection.cs:101` | 建立帶有 proxy 的 HttpClientHandler |  
| AddExternalAuthHttpClient | `Infrastructure/DependencyInjection.cs:53` | 為 ExternalAuthService 設定 proxy |  
| AddTriggerJobHttpClient | `Infrastructure/DependencyInjection.cs:73` | 為 TriggerJobService 設定 proxy |  
| AddRefreshCacheShortLinkHttpClient | `Infrastructure/DependencyInjection.cs:93` | 為 RefreshCacheShortLinkService 設定 proxy |  
| GSheetsServiceInstaller | `Infrastructure/Configurations/GSheetsServiceInstaller.cs:84` | 為 Google Sheets API 設定 proxy |  
  
所有透過這些 HttpClient 發送的請求都會經過 `ProxyUrl` 設定的 proxy 伺服器！  
  
---  
  
## GetUserQuery 深度分析：從 C# 基礎到架構設計  
  
### 前言  
  
用戶想要了解：  
1. 為什麼 `GetUserByUserIdAsync` 會寫到 Domain layer  
2. 為什麼 `GetUserHandler` 裡面包含 `Task`  
3. C# 的基礎概念補充  
  
讓我們從 C# 基礎開始，逐步深入到架構設計。  
  
---  
  
## Part 1: C# 基礎概念  
  
### 1.1 什麼是 `async` 和 `await`？  
  
#### 同步 vs 異步  
  
**同步程式碼（Synchronous）：**  
```csharp  
// 這會阻塞主線程，直到資料庫查詢完成  
public User GetUser(int userId)  
{  
    var user = database.Query("SELECT * FROM Users WHERE UserId = @userId");    // 在資料庫查詢期間，程式會停在這裡等待  
    // 無法處理其他請求  
    return user;}  
```  
  
**問題：**  
- 如果查詢需要 2 秒，這 2 秒內無法處理其他請求  
- 在高流量 API 中會造成效能瓶頸  
  
---  
  
**異步程式碼（Asynchronous）：**  
```csharp  
// 這不會阻塞主線程，可以處理其他請求  
public async Task<User> GetUserAsync(int userId)  
{  
    var user = await database.QueryAsync("SELECT * FROM Users WHERE UserId = @userId");    // 在資料庫查詢期間，主線程可以處理其他請求  
    // 查詢完成後，會回到這裡繼續執行  
    return user;}  
```  
  
**優點：**  
- 在等待 I/O 操作（資料庫、HTTP、檔案）時，不會阻塞主線程  
- 可以同時處理更多請求  
- 提高應用程式的吞吐量  
  
---  
  
### 1.2 什麼是 `Task` 和 `Task<T>`？  
  
`Task` 是 C# 中代表**異步操作**的物件。  
  
#### `Task`（不返回值）  
```csharp  
public async Task SaveDataAsync()  
{  
    await database.SaveAsync();    // 沒有返回值，只執行操作  
}  
```  
  
#### `Task<T>`（返回值為 T）  
```csharp  
public async Task<User> GetUserAsync(int userId)  
{  
    var user = await database.QueryAsync(...);    return user;  // 返回 User 物件  
}  
  
// Task<User> 代表：這是一個異步操作，完成後會返回 User 物件  
```  
  
---  
  
### 1.3 什麼是 Interface（接口）？  
  
Interface 是一個**契約（Contract）**，定義了一個類別應該有哪些方法，但不實現這些方法。  
  
#### 定義 Interface  
```csharp  
// 在 Domain Layer 定義接口  
public interface IAuthRepository  
{  
    // 只定義方法簽名，不實現  
    Task<Result<User>> GetUserByUserIdAsync(int userId);    Task<Result<User>> GetUserByUserNameAsync(string userName);}  
```  
  
#### 實現 Interface  
```csharp  
// 在 Infrastructure Layer 實現接口  
public class AuthRepository : IAuthRepository  
{  
    // 必須實現接口中定義的所有方法  
    public async Task<Result<User>> GetUserByUserIdAsync(int userId)    {        // 實際的資料庫查詢邏輯  
        var criteria = new GetUserByUserIdCriteria { UserId = userId };        var result = await GetDataAsync<User>(criteria);        return result;    }  
    public async Task<Result<User>> GetUserByUserNameAsync(string userName)    {        // 實際的資料庫查詢邏輯  
        var criteria = new GetUserByUserNameCriteria { UserName = userName };        var result = await GetDataAsync<User>(criteria);        return result;    }}  
```  
  
**為什麼要用 Interface？**  
1. **依賴倒轉原則（Dependency Inversion Principle）**：高層模組不應該依賴低層模組，兩者都應該依賴抽象  
2. **可測試性**：可以輕易建立 Mock 物件進行單元測試  
3. **鬆耦合**：業務邏輯不直接依賴資料庫實現，可以輕易替換資料來源  
  
---  
  
### 1.4 什麼是依賴注入（Dependency Injection, DI）？  
  
依賴注入是一種設計模式，物件不自己建立依賴，而是從外部接收依賴。  
  
#### 不使用 DI（錯誤示範）  
```csharp  
public class GetUserHandler  
{  
    private readonly IAuthRepository repository;  
    public GetUserHandler()    {        // ❌ 自己建立依賴，緊耦合  
        this.repository = new AuthRepository();    }}  
```  
  
**問題：**  
- 無法替換實現（例如測試時使用 Mock）  
- 緊耦合，難以維護  
  
---  
  
#### 使用 DI（正確示範）  
```csharp  
public class GetUserHandler  
{  
    private readonly IAuthRepository repository;  
    // ✅ 透過建構函數注入依賴  
    public GetUserHandler(IAuthRepository authRepository)    {        this.repository = authRepository;    }  
    public async Task<Result<UserResponse>> Handle(GetUserQuery request, ...)    {        // 使用注入的 repository        var userResult = await repository.GetUserByUserIdAsync(request.UserId);        // ...    }}  
```  
  
**C# 9.0 Primary Constructor 簡化寫法：**  
```csharp  
// 這兩種寫法完全等價  
public class GetUserHandler(IAuthRepository authRepository)  
{  
    // authRepository 自動成為 private readonly 欄位  
    public async Task<Result<UserResponse>> Handle(GetUserQuery request, ...)    {        var userResult = await authRepository.GetUserByUserIdAsync(request.UserId);        // ...    }}  
```  
  
**DI 容器（.NET 內建）：**  
```csharp  
// 在 Startup 時註冊  
services.AddSingleton<IAuthRepository, AuthRepository>();  
  
// 當需要 IAuthRepository 時，DI 容器會自動提供 AuthRepository 實例  
```  
  
---  
  
## Part 2: 為什麼 `GetUserByUserIdAsync` 寫在 Domain Layer？  
  
### 2.1 Clean Architecture 的四層結構  
  
```  
┌────────────────────────────────────────────────────┐  
│ WebApi Layer (Presentation)                       │  
│ - Endpoints (Minimal API)                         │  
│ - Request/Response Models                         │  
│ - 依賴：Application                               │  
└─────────────────┬──────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────┐  
│ Application Layer (Business Logic)                │  
│ - MediatR Queries/Commands                        │  
│ - Query/Command Handlers                          │  
│ - 依賴：Domain (Interface)                        │  
└─────────────────┬──────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────┐  
│ Domain Layer (Core, No Dependencies)              │  
│ - Entities (User, Campaign, etc.)                 │  
│ - Repository Interfaces (IAuthRepository)         │ ← 這裡！  
│ - Params (參數物件)                                │  
│ - Results (結果封裝)                               │  
│ - Errors (錯誤定義)                                │  
│ - 依賴：無                                         │└─────────────────┬──────────────────────────────────┘  
                  ↑ (依賴倒轉)  
┌────────────────────────────────────────────────────┐  
│ Infrastructure Layer (External Concerns)          │  
│ - Repository Implementations (AuthRepository)     │ ← 實現在這裡！  
│ - Database Commands/Criterias                     │  
│ - Service Implementations                         │  
│ - 依賴：Domain (實現 Interface)                    │└────────────────────────────────────────────────────┘  
```  
  
---  
  
### 2.2 為什麼 Interface 放在 Domain？  
  
#### 依賴倒轉原則（Dependency Inversion Principle）  
  
**傳統的錯誤設計：**  
```  
Application Layer  
    ↓ 依賴  
Infrastructure Layer (AuthRepository)  
```  
  
**問題：**  
- Application 直接依賴具體實現  
- 無法替換資料來源（例如從 SQL 改用 NoSQL）  
- 難以測試  
  
---  
  
**Clean Architecture 的正確設計：**  
```  
Application Layer  
    ↓ 依賴  
Domain Layer (IAuthRepository Interface)  
    ↑ 實現  
Infrastructure Layer (AuthRepository Implementation)  
```  
  
**優點：**  
1. **Application 不知道 Infrastructure 的存在**  
2. **可以隨時替換 Infrastructure 實現**  
3. **易於測試：可以 Mock IAuthRepository**  
  
---  
  
### 2.3 實際程式碼範例  
  
#### Domain Layer - 定義接口  
  
**檔案：** `src/ONEHub.Domain/Repositories/IAuthRepository.cs`  
  
```csharp  
public interface IAuthRepository  
{  
    // 只定義契約，不實現  
    Task<Result<User>> GetUserByUserIdAsync(int userId);    Task<Result<User>> GetUserByUserNameAsync(string userName);    Task<Result> CreateUserAsync(CreateUserParam param);}  
```  
  
**為什麼放在 Domain？**  
- Domain 是核心業務邏輯層，定義了「我需要什麼」  
- Domain 不關心「如何實現」，只關心「需要哪些功能」  
- 這是**抽象**，不是具體實現  
  
---  
  
#### Infrastructure Layer - 實現接口  
  
**檔案：** `src/ONEHub.Infrastructure/Repositories/AuthRepository.cs`  
  
```csharp  
public class AuthRepository(IDynamicRepository dynamicRepository)  
    : BaseRepository(dynamicRepository), IAuthRepository{  
    // 實現 IAuthRepository 接口  
    public async Task<Result<User>> GetUserByUserIdAsync(int userId)    {        // 實際的資料庫查詢邏輯  
        var criteria = new GetUserByUserIdCriteria { UserId = userId };        var result = await GetDataAsync<User>(criteria);  
        if (result.IsSuccess && result.Data is null)        {            return Result<User>.Failure(AuthError.UserNotFound);        }  
        return result;    }  
    public async Task<Result<User>> GetUserByUserNameAsync(string userName)    {        var criteria = new GetUserByUserNameCriteria { UserName = userName };        var result = await GetDataAsync<User>(criteria);  
        if (result.IsSuccess && result.Data is null)        {            return Result<User>.Failure(AuthError.UserNotFound);        }  
        return result;    }  
    public async Task<Result> CreateUserAsync(CreateUserParam param)    {        var command = new CreateUserCommand        {            UserName = param.UserName,            PasswordHash = param.PasswordHash,            // ...        };        return await ExecuteCommandAsync(command);    }}  
```  
  
**為什麼放在 Infrastructure？**  
- Infrastructure 是具體實現層，負責「如何實現」  
- 實現細節包括：使用哪個 ORM、呼叫哪個 Stored Procedure、如何處理錯誤  
- Application 不需要知道這些細節  
  
---  
  
#### Application Layer - 使用接口  
  
**檔案：** `src/ONEHub.Application/Features/Auth/Queries/GetUserQuery.cs`  
  
```csharp  
// Handler 只依賴 IAuthRepository（Domain 的接口）  
public class GetUserHandler(IAuthRepository authRepository)  
    : IRequestHandler<GetUserQuery, Result<UserResponse>>{  
    public async Task<Result<UserResponse>> Handle(        GetUserQuery request,        CancellationToken cancellationToken)    {        // 呼叫接口方法，不知道具體實現  
        var userResult = await authRepository.GetUserByUserIdAsync(request.UserId);        //                     ↑ 這是 Interface 方法  
  
        if (userResult.IsFailure)        {            return Result<UserResponse>.Failure(userResult.Error);        }  
        if (userResult.Data is null)        {            return Result<UserResponse>.Failure(AuthError.UserNotFound);        }  
        var result = new UserResponse(            userResult.Data.UserId,            userResult.Data.UserName,            userResult.Data.Avatar        );        return Result<UserResponse>.Success(result);    }}  
```  
  
**為什麼只依賴接口？**  
- Application 是業務邏輯層，只關心「做什麼」  
- 不關心資料從 SQL、MongoDB、還是 API 來  
- 可以輕易替換資料來源而不修改業務邏輯  
  
---  
  
### 2.4 依賴流向圖  
  
```  
┌──────────────────────────────────────────────────────┐  
│ Application Layer                                    │  
│                                                      │  
│ GetUserHandler(IAuthRepository authRepository)      │  
│     ↓ 依賴                                            │└──────────────────────────────────────────────────────┘  
         ↓ 只知道接口，不知道實現  
┌──────────────────────────────────────────────────────┐  
│ Domain Layer                                         │  
│                                                      │  
│ interface IAuthRepository                            │  
│ {                                                    │  
│     Task<Result<User>> GetUserByUserIdAsync(int);   │  
│ }                                                    │  
└──────────────────────────────────────────────────────┘  
         ↑ 實現接口  
┌──────────────────────────────────────────────────────┐  
│ Infrastructure Layer                                 │  
│                                                      │  
│ class AuthRepository : IAuthRepository               │  
│ {                                                    │  
│     public async Task<Result<User>>                  │  
│         GetUserByUserIdAsync(int userId)             │  
│     {                                                │  
│         // 實際的資料庫查詢                            ││     }                                                │  
│ }                                                    │  
└──────────────────────────────────────────────────────┘  
```  
  
---  
  
## Part 3: 為什麼 `GetUserHandler` 裡面包含 `Task`？  
  
### 3.1 MediatR 的 Handler 模式  
  
#### 什麼是 MediatR？  
  
MediatR 是一個實現**中介者模式（Mediator Pattern）**的 .NET 函式庫。  
  
**不使用 MediatR（錯誤示範）：**  
```csharp  
// Endpoint 直接依賴 Repositorypublic class AuthEndpoint  
{  
    private readonly IAuthRepository repository;  
    public AuthEndpoint(IAuthRepository repository)    {        this.repository = repository;    }  
    public async Task<Result<UserResponse>> GetUser(int userId)    {        // ❌ 業務邏輯寫在 Endpoint，違反單一職責原則  
        var userResult = await repository.GetUserByUserIdAsync(userId);  
        if (userResult.IsFailure)            return Result<UserResponse>.Failure(userResult.Error);  
        var result = new UserResponse(            userResult.Data.UserId,            userResult.Data.UserName,            userResult.Data.Avatar        );        return Result<UserResponse>.Success(result);    }}  
```  
  
**問題：**  
- Endpoint 包含業務邏輯  
- 難以重用業務邏輯  
- 難以測試  
  
---  
  
**使用 MediatR（正確示範）：**  
  
```  
Endpoint (WebApi)  
    ↓ Send Query/CommandMediatR (中介者)  
    ↓ 找到對應的 HandlerHandler (Application)  
    ↓ 執行業務邏輯  
Repository (Infrastructure)  
    ↓ 查詢資料庫  
Return Result  
```  
  
---  
  
### 3.2 MediatR 的完整流程  
  
#### 步驟 1：定義 Query  
  
**檔案：** `src/ONEHub.Application/Features/Auth/Queries/GetUserQuery.cs:9`  
  
```csharp  
// Query 定義：我想要什麼資料  
public class GetUserQuery : BaseQuery<UserResponse>;  
//                          ↑ 繼承 BaseQuery，自動有 UserId, Ip, Host  
// Response 定義：返回什麼格式  
public record UserResponse(int UserId, string UserName, string Avatar);  
```  
  
**BaseQuery 定義：**  
```csharp  
// 所有 Query 的基底類別  
public abstract class BaseQuery<TResponse> : IRequest<Result<TResponse>>, IRequiresUserContext  
    where TResponse : class{  
    public int UserId { get; set; }       // 當前用戶 ID（自動注入）  
    public string Ip { get; set; } = string.Empty;        // 請求 IP（自動注入）  
    public string Host { get; set; } = string.Empty;      // 請求 Host（自動注入）  
}  
```  
  
**`IRequest<Result<TResponse>>` 的意義：**  
- `IRequest<T>` 是 MediatR 的接口，表示「這是一個請求」  
- `Result<TResponse>` 表示「這個請求會返回 Result<UserResponse>」  
- MediatR 會找到對應的 `IRequestHandler<GetUserQuery, Result<UserResponse>>`  
  
---  
  
#### 步驟 2：定義 Handler  
  
**檔案：** `src/ONEHub.Application/Features/Auth/Queries/GetUserQuery.cs:13-36`  
  
```csharp  
public class GetUserHandler(IAuthRepository authRepository)  
    : IRequestHandler<GetUserQuery, Result<UserResponse>>    //  ↑ 實現 MediatR 的 Handler 接口  
{  
    // MediatR 會自動呼叫這個方法  
    public async Task<Result<UserResponse>> Handle(        GetUserQuery request,              // ← Query 物件  
        CancellationToken cancellationToken)  // ← 取消令牌（用於取消長時間操作）  
    {        // 1. 呼叫 Repository 取得資料  
        var userResult = await authRepository.GetUserByUserIdAsync(request.UserId);        //               ↑ async/await，不阻塞主線程  
  
        // 2. 檢查是否失敗  
        if (userResult.IsFailure)        {            return Result<UserResponse>.Failure(userResult.Error);        }  
        // 3. 檢查資料是否為 null        if (userResult.Data is null)        {            return Result<UserResponse>.Failure(AuthError.UserNotFound);        }  
        // 4. 將 Domain Entity 轉換為 Response DTO        var result = new UserResponse(            userResult.Data.UserId,            userResult.Data.UserName,            userResult.Data.Avatar        );  
        // 5. 返回成功結果  
        return Result<UserResponse>.Success(result);    }}  
```  
  
**為什麼返回 `Task<Result<UserResponse>>`？**  
  
1. **`Task<T>`**：異步操作，不阻塞主線程  
2. **`Result<UserResponse>`**：封裝成功/失敗狀態 + 資料  
3. **完整類型**：`Task<Result<UserResponse>>` = 異步操作完成後返回 Result 封裝的 UserResponse  
  
---  
  
#### 步驟 3：Endpoint 發送 Query  
  
**檔案：** `src/ONEHub.WebApi/Features/Auth/AuthEndpoints.cs`  
  
```csharp  
public static class AuthEndPoint  
{  
    public static IEndpointRouteBuilder RegisterAuthEndpoints(this IEndpointRouteBuilder endpoints)    {        var group = endpoints.MapGroup("/api/auth").RequireAuthorization();  
        group.MapGet("/user", GetUser);  // ← 註冊 GET /api/auth/user        return group;    }  
    private static async Task<Results<Ok<Result<UserResponse>>, ValidationProblem>> GetUser(        IMediator mediator)  // ← 只注入 MediatR，不注入 Repository！  
    {        // 1. 建立 Query        var query = new GetUserQuery();        // UserId, Ip, Host 會由 Pipeline Behavior 自動注入  
  
        // 2. 透過 MediatR 發送 Query        var result = await mediator.Send(query);        //                  ↑ MediatR 會找到 GetUserHandler 並執行  
  
        // 3. 返回結果  
        return TypedResults.Ok(result);    }}  
```  
  
**為什麼 Endpoint 只注入 IMediator？**  
- Endpoint 不關心業務邏輯  
- MediatR 會自動路由到對應的 Handler  
- 保持 Endpoint 簡潔，只負責 HTTP 請求/回應  
  
---  
  
### 3.3 完整流程圖  
  
```  
┌────────────────────────────────────────────────────────┐  
│ 1. Frontend 發送 HTTP 請求                              ││    GET /api/auth/user                                  │  
│    Headers: Authorization: Bearer <token>              │  
└─────────────────┬──────────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────────┐  
│ 2. WebApi Layer - AuthEndpoint.GetUser()              │  
│                                                        │  
│    var query = new GetUserQuery();                    │  
│    var result = await mediator.Send(query);           │  
│                          ↓                             │  
└─────────────────┬──────────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────────┐  
│ 3. MediatR Pipeline Behavior                          │  
│    UserContextBehavior 自動注入：                       ││      - query.UserId = 從 JWT Token 解析               ││      - query.Ip = 請求 IP                              ││      - query.Host = 請求 Host                          │└─────────────────┬──────────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────────┐  
│ 4. Application Layer - GetUserHandler.Handle()        │  
│                                                        │  
│    var userResult = await authRepository               │  
│        .GetUserByUserIdAsync(request.UserId);         │  
│                          ↓                             │  
└─────────────────┬──────────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────────┐  
│ 5. Infrastructure Layer - AuthRepository               │  
│                                                        │  
│    var criteria = new GetUserByUserIdCriteria {       │  
│        UserId = userId                                │  
│    };                                                 │  
│    var result = await GetDataAsync<User>(criteria);   │  
│                          ↓                             │  
└─────────────────┬──────────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────────┐  
│ 6. Database (Fanex.Data)                              │  
│    執行 Stored Procedure: OH_User_Sel                  ││    返回: User { UserId, UserName, Avatar }            │  
└─────────────────┬──────────────────────────────────────┘  
                  ↓┌────────────────────────────────────────────────────────┐  
│ 7. 結果返回                                             ││    Infrastructure → Application → MediatR → Endpoint  │  
│    Result<User> → Result<UserResponse> → HTTP 200     │  
│    { errorCode: 0, data: { userId, userName, avatar }}│  
└────────────────────────────────────────────────────────┘  
```  
  
---  
  
## Part 4: 為什麼使用 `Task` 包裝？  
  
### 4.1 HTTP 請求的完整生命週期  
  
```csharp  
// Endpoint 方法簽名  
private static async Task<Results<Ok<Result<UserResponse>>, ValidationProblem>> GetUser(  
    IMediator mediator){  
    var query = new GetUserQuery();    var result = await mediator.Send(query);    //           ↑ await 等待異步操作完成  
    return TypedResults.Ok(result);}  
```  
  
**分解說明：**  
  
1. **`async`**：標記這是異步方法  
2. **`Task<...>`**：返回一個異步操作的 Promise  
3. **`await mediator.Send(query)`**：等待 MediatR 完成處理  
4. **`mediator.Send(query)` 會呼叫 Handler 的 `Handle` 方法**  
5. **`Handle` 方法也是 `async Task<...>`**，因為它要呼叫 Repository  
6. **Repository 方法也是 `async Task<...>`**，因為它要查詢資料庫  
  
---  
  
### 4.2 為什麼整條鏈都用 `async/await`？  
  
```  
Endpoint (async/await)  
    ↓ await mediator.Send()Handler (async/await)  
    ↓ await repository.GetUserByUserIdAsync()Repository (async/await)  
    ↓ await database.QueryAsync()Database  
```  
  
**原因：**  
1. 資料庫查詢是 I/O 操作（可能需要數百毫秒）  
2. 如果用同步方式，主線程會被阻塞  
3. 使用異步方式，在等待期間可以處理其他 HTTP 請求  
4. 提高應用程式的吞吐量  
  
---  
  
### 4.3 async/await 的實際效果  
  
**同步版本（錯誤）：**  
```csharp  
// ❌ 阻塞主線程  
public User GetUser(int userId)  
{  
    var user = database.Query(...);  // 假設需要 500ms    // 在這 500ms 內，主線程無法處理其他請求  
    return user;}  
  
// 如果有 100 個請求同時進來  
// 需要 100 * 500ms = 50 秒才能全部處理完  
```  
  
**異步版本（正確）：**  
```csharp  
// ✅ 不阻塞主線程  
public async Task<User> GetUserAsync(int userId)  
{  
    var user = await database.QueryAsync(...);  // 假設需要 500ms    // 在等待期間，主線程可以處理其他請求  
    return user;}  
  
// 如果有 100 個請求同時進來  
// 可以同時發起 100 個資料庫查詢  
// 總時間大約 500ms（假設資料庫可以並行處理）  
```  
  
---  
  
## Part 5: Result Pattern 補充  
  
### 5.1 為什麼用 Result<T> 而不是直接返回 T？  
  
#### 傳統錯誤處理（使用 Exception）  
  
```csharp  
// ❌ 使用 Exceptionpublic async Task<User> GetUserByUserIdAsync(int userId)  
{  
    var user = await database.QueryAsync(...);  
    if (user is null)    {        throw new UserNotFoundException($"User {userId} not found");        // Exception 會破壞正常流程，需要 try-catch 處理  
    }  
    return user;}  
  
// 呼叫端需要 try-catchtry  
{  
    var user = await repository.GetUserByUserIdAsync(userId);}  
catch (UserNotFoundException ex)  
{  
    // 錯誤處理  
}  
```  
  
**問題：**  
- Exception 性能較差（建立 Exception 物件很昂貴）  
- 不知道方法可能拋出哪些 Exception（沒有編譯時期檢查）  
- 錯誤處理邏輯分散在 try-catch 區塊中  
  
---  
  
#### Result Pattern（推薦）  
  
```csharp  
// ✅ 使用 Result<T>public async Task<Result<User>> GetUserByUserIdAsync(int userId)  
{  
    var user = await database.QueryAsync(...);  
    if (user is null)    {        // 返回失敗結果，不拋出 Exception        return Result<User>.Failure(AuthError.UserNotFound);    }  
    // 返回成功結果  
    return Result<User>.Success(user);}  
  
// 呼叫端使用 IsSuccess/IsFailure 檢查  
var userResult = await repository.GetUserByUserIdAsync(userId);  
  
if (userResult.IsFailure)  
{  
    // 錯誤處理  
    return Result<UserResponse>.Failure(userResult.Error);}  
  
var user = userResult.Data;  // 安全取得資料  
```  
  
**優點：**  
1. **明確的錯誤處理**：返回值清楚表明可能失敗  
2. **性能更好**：不建立 Exception 物件  
3. **編譯時期檢查**：忘記檢查 IsSuccess 會有警告  
4. **統一的錯誤格式**：所有錯誤都有 ErrorCode 和 ErrorMessage  
  
---  
  
### 5.2 Result<T> 的實現  
  
**檔案：** `src/ONEHub.Domain/Results/Result.cs`  
  
```csharp  
public class Result  
{  
    public int ErrorCode { get; }    public string ErrorMessage { get; }    public bool IsSuccess => ErrorCode == 0;    public bool IsFailure => !IsSuccess;  
    // 成功  
    public static Result Success() => new Result(0, string.Empty);  
    // 失敗  
    public static Result Failure(Error error) => new Result(error.Code, error.Message);}  
  
public class Result<T> : Result  
{  
    public T? Data { get; }  
    // 成功並帶資料  
    public static Result<T> Success(T data) => new Result<T>(0, string.Empty, data);  
    // 失敗  
    public static new Result<T> Failure(Error error) => new Result<T>(error.Code, error.Message, default);}  
```  
  
**使用範例：**  
```csharp  
// Handler 中使用  
public async Task<Result<UserResponse>> Handle(GetUserQuery request, ...)  
{  
    var userResult = await authRepository.GetUserByUserIdAsync(request.UserId);  
    // 檢查失敗  
    if (userResult.IsFailure)    {        return Result<UserResponse>.Failure(userResult.Error);    }  
    // 檢查 null    if (userResult.Data is null)    {        return Result<UserResponse>.Failure(AuthError.UserNotFound);    }  
    // 成功  
    return Result<UserResponse>.Success(new UserResponse(...));}  
```  
  
---  
  
## Part 6: 完整程式碼標註解釋  
  
### GetUserQuery.cs 完整分析  
  
```csharp  
using MediatR;                      // MediatR 函式庫  
using ONEHub.Application.Features.Shared;  // BaseQuery  
using ONEHub.Domain.Errors;         // AuthError  
using ONEHub.Domain.Repositories;   // IAuthRepository  
using ONEHub.Domain.Results;        // Result<T>  
  
namespace ONEHub.Application.Features.Auth.Queries;  
  
// ===== Query 定義 =====// 這是一個「請求」，表示「我想要取得使用者資料」  
public class GetUserQuery : BaseQuery<UserResponse>;  
// ↑ 繼承 BaseQuery，自動有 UserId, Ip, Host 屬性  
// ↑ BaseQuery<UserResponse> 表示返回 Result<UserResponse>  
// ===== Response 定義 =====// 這是「回應格式」，定義返回哪些欄位  
public record UserResponse(int UserId, string UserName, string Avatar);  
// ↑ record 是 C# 9.0 的不可變型別（Immutable）  
// ↑ 相當於：class UserResponse { public int UserId { get; init; } ... }  
  
// ===== Handler 定義 =====// 這是「處理器」，負責處理 GetUserQuerypublic class GetUserHandler(IAuthRepository authRepository)  
// ↑ Primary Constructor，相當於：  
//   private readonly IAuthRepository authRepository;  
//   public GetUserHandler(IAuthRepository authRepository)  
//   {  
//       this.authRepository = authRepository;  
//   }  
    : IRequestHandler<GetUserQuery, Result<UserResponse>>    // ↑ 實現 MediatR 的 Handler 接口  
    // ↑ 表示：處理 GetUserQuery，返回 Result<UserResponse>{  
    // ===== Handle 方法 =====    // MediatR 會自動呼叫這個方法  
    public async Task<Result<UserResponse>> Handle(        GetUserQuery request,              // ← Query 物件（包含 UserId）  
        CancellationToken cancellationToken)  // ← 取消令牌（長時間操作可取消）  
    {        // ===== 步驟 1：呼叫 Repository 取得 User =====        var userResult = await authRepository.GetUserByUserIdAsync(request.UserId);        // ↑ await：等待異步操作完成（不阻塞主線程）  
        // ↑ authRepository 是注入的 IAuthRepository        // ↑ GetUserByUserIdAsync 返回 Task<Result<User>>        // ↑ userResult 類型是 Result<User>  
        // ===== 步驟 2：檢查操作是否失敗 =====        if (userResult.IsFailure)        {            // 如果失敗，直接返回失敗結果  
            return Result<UserResponse>.Failure(userResult.Error);        }  
        // ===== 步驟 3：檢查資料是否為 null =====        if (userResult.Data is null)        {            // 如果資料為 null，返回 UserNotFound 錯誤  
            return Result<UserResponse>.Failure(AuthError.UserNotFound);        }  
        // ===== 步驟 4：將 Domain Entity 轉換為 Response DTO =====        var result = new UserResponse(            userResult.Data.UserId,      // 從 User 取得 UserId            userResult.Data.UserName,    // 從 User 取得 UserName            userResult.Data.Avatar       // 從 User 取得 Avatar        );        // ↑ 為什麼要轉換？  
        //   - User 是 Domain Entity（可能包含敏感資訊，如 PasswordHash）  
        //   - UserResponse 是 DTO（只包含前端需要的欄位）  
  
        // ===== 步驟 5：返回成功結果 =====        return Result<UserResponse>.Success(result);        // ↑ 封裝成 Result<UserResponse>        // ↑ 返回給 Endpoint，最終轉為 JSON 給前端  
    }}  
```  
  
---  
  
## Part 7: 架構設計總結  
  
### 7.1 為什麼這樣設計？  
  
| 設計決策 | 原因 |  
|---------|------|  
| **Interface 放在 Domain** | 依賴倒轉原則，Application 不依賴 Infrastructure |  
| **使用 async/await** | I/O 操作不阻塞主線程，提高吞吐量 |  
| **使用 MediatR** | 解耦 Endpoint 和 Handler，業務邏輯集中管理 |  
| **使用 Result<T>** | 明確的錯誤處理，避免 Exception 性能問題 |  
| **使用 DI** | 鬆耦合，易於測試和替換實現 |  
  
---  
  
### 7.2 完整依賴關係  
  
```  
┌────────────────────────────────────────────────────────┐  
│ WebApi (Endpoint)                                      │  
│   - 注入 IMediator                                      ││   - 不知道 Handler 和 Repository                        │└─────────────────┬──────────────────────────────────────┘  
                  ↓ 依賴  
┌────────────────────────────────────────────────────────┐  
│ Application (Handler)                                  │  
│   - 注入 IAuthRepository (Domain 的接口)                │  
│   - 不知道 AuthRepository 的具體實現                     │└─────────────────┬──────────────────────────────────────┘  
                  ↓ 依賴  
┌────────────────────────────────────────────────────────┐  
│ Domain (Interface + Entities)                          │  
│   - IAuthRepository 接口定義                            ││   - User Entity                                        │  
│   - 無任何外部依賴                                       │└─────────────────────────────────────────────────────────┘  
                  ↑ 實現  
┌────────────────────────────────────────────────────────┐  
│ Infrastructure (Repository Implementation)             │  
│   - AuthRepository 實現 IAuthRepository                ││   - 依賴 Fanex.Data 進行資料庫查詢                       │└────────────────────────────────────────────────────────┘  
```  
  
---  
  
### 7.3 測試友好的設計  
  
**單元測試 Handler（不需要真實資料庫）：**  
  
```csharp  
[Fact]  
public async Task GetUserHandler_Should_Return_User_When_Exists()  
{  
    // Arrange：建立 Mock Repository    var mockRepo = new Mock<IAuthRepository>();    mockRepo.Setup(x => x.GetUserByUserIdAsync(It.IsAny<int>()))        .ReturnsAsync(Result<User>.Success(new User        {            UserId = 1,            UserName = "testuser",            Avatar = "avatar.jpg"        }));  
    var handler = new GetUserHandler(mockRepo.Object);    var query = new GetUserQuery { UserId = 1 };  
    // Act：執行 Handler    var result = await handler.Handle(query, CancellationToken.None);  
    // Assert：驗證結果  
    Assert.True(result.IsSuccess);    Assert.Equal(1, result.Data!.UserId);    Assert.Equal("testuser", result.Data.UserName);}  
```  
  
**為什麼可以這樣測試？**  
- Handler 只依賴 IAuthRepository（接口）  
- 可以用 Mock 替代真實的 AuthRepository  
- 不需要連接資料庫，測試速度快  
  
---  
  
## 總結：關鍵概念回顧  
  
### C# 基礎  
1. **`async/await`**：異步編程，不阻塞主線程  
2. **`Task<T>`**：代表異步操作，完成後返回 T  
3. **Interface**：定義契約，不實現細節  
4. **Dependency Injection**：從外部注入依賴，鬆耦合  
  
### 架構設計  
1. **Interface 放在 Domain**：依賴倒轉原則，高層不依賴低層  
2. **MediatR Handler**：解耦 Endpoint 和業務邏輯  
3. **Result Pattern**：統一的錯誤處理，避免 Exception  
4. **Clean Architecture**：四層結構，清晰的依賴方向  
  
### 實際流程  
```  
HTTP Request  
    ↓Endpoint (注入 IMediator)    ↓MediatR Pipeline (注入 UserId)    ↓Handler (注入 IAuthRepository)    ↓Repository (實現 IAuthRepository)    ↓Database  
    ↓Result<User> → Result<UserResponse> → JSON  
```  
  
---  
  
**關鍵檔案位置：**  
- Query: `/src/ONEHub.Application/Features/Auth/Queries/GetUserQuery.cs`  
- Repository Interface: `/src/ONEHub.Domain/Repositories/IAuthRepository.cs`  
- Repository Implementation: `/src/ONEHub.Infrastructure/Repositories/AuthRepository.cs`  
- BaseQuery: `/src/ONEHub.Application/Features/Shared/BaseQuery.cs`  
- Result: `/src/ONEHub.Domain/Results/Result.cs`

