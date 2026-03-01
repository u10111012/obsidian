# Video Upload Workflow Analysis

## 系統概述
VideoLibrary API 提供完整的影片上傳、管理和刪除功能，整合 AWS S3 儲存和微服務架構。

## API 端點架構

### Controller: VideoLibraryController
**Base Route**: `ApiV2/CMS/VideoLibrary`

## 核心功能流程

### 1. 影片列表查詢
**API**: `POST /ApiV2/CMS/VideoLibrary/GetVideoList`
- **權限**: 68, 1
- **後台流程**: adminSite → adminApi → CommonService 
- 前台流程: nx-onetwobet (SSR) → membersite(redis) → CommonService

### 2. 影片詳情查詢
**API**: `POST /ApiV2/CMS/VideoLibrary/GetVideoById`
- **權限**: 68, 1
- **後台流程**: adminSite → adminApi → CommonService

### 3. 影片儲存設定
**API**: `POST /ApiV2/CMS/VideoLibrary/SetVideo`
- **權限**: 68, 3
- **後台流程**: adminSite → adminApi → CommonService
- **特殊處理**(adminApi 處理):
  - TypeId = 2 (VideoType.S3) 觸發 S3 檔案複製
  - 執行 temp/ → 正式路徑的檔案遷移(CopyObjectAsync)

## 影片上傳完整流程

### 步驟 1: 初始化上傳
**API**: `POST /ApiV2/CMS/VideoLibrary/InitiateVideoUpload`
**權限**: 68, 3

**驗證檢查**:
- 檔案名稱和副檔名驗證
- S3 規範檔名驗證 (ValidateFileName)
- 檔案大小限制 ≤5GB
- Content Type 必須為 `video/`

**執行步驟**:
1. 產生唯一 S3 Key: `temp/videos/{siteName}/SponsorshipsVideo/{fileName}`
2. 初始化 S3 Multipart Upload
3. 計算分片配置 (10MB per part)

**S3 操作**: `InitiateMultipartUploadAsync`

### 步驟 2: 取得分片上傳 URL
**API**: `POST /ApiV2/CMS/VideoLibrary/GetUploadPartPresignedUrl`
**權限**: 68, 3

**功能**:
- 產生分片上傳的 Pre-signed URL
- URL 有效期: 1 小時
- 支援多分片並行上傳

**S3 操作**: `GetPresignedUrlForUploadPartAsync`

### 步驟 3: 完成上傳
**API**: `POST /ApiV2/CMS/VideoLibrary/CompleteVideoUpload`
**權限**: 68, 3

**驗證和執行**:
- 驗證 Key、UploadId 和 Parts 參數
- 驗證分片資訊 (PartNumber 和 ETag)
- 完成 S3 Multipart Upload
- 失敗時自動清理資源

**S3 操作**:
- `CompleteMultipartUploadAsync`
- `AbortMultipartUploadAsync` (失敗時)

## 圖片上傳流程

### 圖片上傳 URL 生成
**API**: `POST /ApiV2/CMS/VideoLibrary/GetImageUploadPresignedUrl`
**權限**: 68, 3

**支援格式**: .jpg, .jpeg, .png, .gif, .webp
**檔案路徑**: `temp/images/{siteName}/SponsorshipsVideo/{fileName}`
**URL 有效期**: 1 小時

**S3 操作**: `GetPresignedUrlForDirectUploadAsync`

## 影片刪除流程

### 刪除影片
**API**: `POST /ApiV2/CMS/VideoLibrary/DeleteVideo`
**權限**: 68, 4

**執行步驟**:
1. 查詢影片相關 S3 資產 (`Admin_VideoLibraryAssetPreview_Get`)
2. 批次刪除 S3 物件 (`DeleteObjectsAsync`)
3. 記錄 S3 刪除錯誤
4. 執行資料庫刪除 (`Admin_VideoLibrary_Delete`)

## S3 儲存架構

### Bucket 配置
**設定鍵**: `AWSSponsorshipVideoBucketName`

### 檔案路徑結構
```
臨時路徑:
- temp/videos/{siteName}/SponsorshipsVideo/{fileName}
- temp/images/{siteName}/SponsorshipsVideo/{fileName}

正式路徑:
- videos/{siteName}/SponsorshipsVideo/{fileName}
- images/{siteName}/SponsorshipsVideo/{fileName}
```

### S3 操作總覽
- **InitiateMultipartUploadAsync**: 初始化大檔案分片上傳
- **GetPresignedUrlForUploadPartAsync**: 產生分片上傳預簽 URL
- **CompleteMultipartUploadAsync**: 完成分片上傳
- **AbortMultipartUploadAsync**: 中止上傳並清理
- **GetPresignedUrlForDirectUploadAsync**: 產生直接上傳預簽 URL
- **CopyObjectAsync**: 複製物件從 temp/ 到正式路徑
- **DeleteObjectsAsync**: 批次刪除物件

## 系統依賴
### DB 主表與 SP 

### **📂 SP

- Admin_LangIdBySiteId_Get
    
- Admin_VideoLibrary_Delete
    
- Admin_VideoLibraryAssetPreview_Get
    
- Common_VideoLibrary_Get
    
- Common_VideoLibrary_GetById
    
- Common_VideoLibrary_Set
    

### **📂 Table

- VideoAssetLite
    
- VideoLibrary
    

