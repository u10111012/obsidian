# BWING Deposit 业务逻辑重点整理  

  
---  
  
### 2. extraDataType（额外数据类型）  
  
**枚举值**：  
```typescript  
enum DepositExtraDataTypeEnum {  
  none = 0,                   // 不需要账户信息  
  bankCard = 1,              // 需要银行卡账户  
  eWallet = 2,               // 需要电子钱包账户  
  bankCardOrEWallet = 3,     // 银行卡或电子钱包（至少一个）  
  loadCard = 4,              // 充值卡信息（code/serial）  
}  
```  
  
**数据来源**：支付渠道数据中的 `extraDataType` 字段  
  
**验证逻辑**：  
  
| extraDataType | 必填字段 | 优先级 |  
|---------------|---------|--------|  
| 0 (none) | 无 | - |  
| 1 (bankCard) | custBankAccount | - |  
| 2 (eWallet) | custEWalletAccount | - |  
| 3 (bankCardOrEWallet) | 至少一个 | 优先使用电子钱包 |  
| 4 (loadCard) | code + serial | - |  
  
**前端展示逻辑**：  
```typescript  
const { noneRequired, bankCardRequired, eWalletRequired,  
        bankCardOrEWalletRequired, loadCardRequired } =  getRequiredFieldsByExtraDataType(extraDataType)  
// 根据不同类型显示对应的输入组件  
if (bankCardRequired || eWalletRequired || bankCardOrEWalletRequired) {  
  // 显示银行卡/电子钱包选择器  
}  
if (loadCardRequired) {  
  // 显示卡号/序列号输入框  
}  
```  
  
---  
  
### 3. mode（支付处理模式）  
  
**枚举值**：  
```typescript  
enum DepositActionModeEnum {  
  inHtml = 1,      // 开新窗口，将 HTML 置入，form post  
  windowOpen = 2,  // 开新窗口，导转 URL  json = 3,        // get api, response json}  
```  
  
**数据来源**：创建在线存款 API 响应中的 `mode` 字段  
  
  
**处理逻辑（payment-launcher 页面）**：  
  
| mode           | 处理方式                              |     |
| -------------- | --------------------------------- | --- |
| 1 (inHtml)     | 创建隐藏表单，填充 formData，自动提交到 url      |     |
| 2 (windowOpen) | 直接重定向到 url                        |     |
| 3 (json)       | TopUpCard: 关闭窗口<br>其他: 显示 QR Code |     |
  
**完整数据流**：  
```  
用户提交表单  
  ↓前端打开新窗口: /payment-launcher  
  ↓调用创建存款接口  
  ↓后端返回: { transId, mode, url, formData }  
  ↓通知子窗口: postMessage('PAYMENT_DATA_READY')  
  ↓子窗口根据 mode 处理  
```  
  
---  
  
## 二、支付类型与字段要求  
  
### DepositType 枚举  
```typescript  
enum DepositTypeEnum {  
  OnlineBanking = 1    // 网络银行转账  
  EWallet = 2          // 电子钱包  
  BankTransfer = 3     // 银行转账（本地银行）  
  CryptoPay = 4        // 加密货币  
  TopUpCard = 5        // 充值卡  
  QRPay = 6            // QR码支付  
  AutoChannel = 7      // 自动渠道  
  CryptoWallet = 8     // 加密钱包  
  QuickTransfer = 9    // 快速转账  
  ChatTransfer = 10    // 聊天转账  
  DigitalWallet = 11   // 数字钱包  
  QrLite = 12          // 简化QR  
  LinePay = 99         // LINE Pay}  
```  
  
---  
  
### 渠道选择模式  
  
#### 模式 1: sysId 模式（银行选择）  
  
**使用场景**：BankTransfer、OnlineBanking、AutoChannel  
  
**数据结构**：  
```typescript  
type TBankInfoSysData = {  sysId: number              // 银行系统ID  
  sysName: string            // 银行名称  
  bankId: number             // 银行ID  
  supportBanks: TSupportBankData[]  // 支持的银行列表  
}  
```  
  
**流程**：  
```  
1. 获取银行系统列表  
2. 用户选择银行系统（sysId）  
3. 显示该系统下的支持银行列表  
4. 用户选择具体银行（bankId）  
5. 自动更新 minAmount / maxAmount```  
  
#### 模式 2: groupId 模式（支付组选择）  
  
**使用场景**：EWallet、QRPay、Crypto、TopUpCard、QrLite  
  
**数据结构**：  
```typescript  
type TPaymentGroupChannelsData = {  groupId: number              // 支付组ID  
  groupName: string            // 组名称  
  displayGroupName: string     // 显示名称  
  supportChannels: TSupportChannelData[]  // 支持的渠道列表  
}  
  
type TSupportChannelData = {  payId: number                // 支付ID  
  groupId: number              // 所属支付组ID  
  channelId: number            // 渠道ID  
  channelName: string          // 渠道名称  
  mode: number                 // DepositActionModeEnum  extraDataType: number        // DepositExtraDataTypeEnum  minAmount: number            // 最小金额  
  maxAmount: number            // 最大金额  
  depositType: number          // DepositTypeEnum}  
```  
  
**流程**：  
```  
1. 获取支付方式列表  
2. 用户选择支付组（groupId）  
3. 自动获取该组的第一个渠道信息  
4. 提取 mode, extraDataType, minAmount, maxAmount```  
  
---  
  
### BankTransfer 特殊字段  
  
#### selectBank 字段  
```typescript  
type TPaymentChannelBanksData = {  selectBank: boolean          // 是否需要选择银行  
  supportBanks: TSupportBankData[]  
}  
```  
  
**使用逻辑**：  
- `selectBank === true`：显示银行选择列表  
- 用户必须从 `supportBanks` 中选择  
- 选择后更新该银行的 minAmount / maxAmount  
  

```  
  
---  
  
## 三、表单验证规则  
  
### 基础验证（所有类型共用）  
  
```typescript  
// 1. 金额必填且必须是数字  
z.object({  
  amount: z.coerce.number(),  minAmount: z.number(),  maxAmount: z.number(),})  
  
// 2. 金额范围验证  
.refine(data => data.amount >= data.minAmount, {  
  message: 'Label_General_AmountLessThan',  path: ['amount'],})  
.refine(data => data.amount <= data.maxAmount, {  
  message: 'Label_General_NotInLimit',  path: ['amount'],})  
```  
  
### TopUpCard 特殊验证  
  
```typescript  
.superRefine((data, ctx) => {  
  // 只在 extraDataType === loadCard 时验证  
  if (data.extraDataType === DepositExtraDataTypeEnum.loadCard) {    // 验证卡号  
    if (!data.code || data.code.trim() === '') {      ctx.addIssue({        code: z.ZodIssueCode.custom,        message: 'Label_General_Required',        path: ['code'],      })    }  
    // 验证序列号  
    if (!data.serial || data.serial.trim() === '') {      ctx.addIssue({        code: z.ZodIssueCode.custom,        message: 'Label_General_Required',        path: ['serial'],      })    }  }})  
```  
  
### extraDataType 验证  
  
```typescript  
function validatePayAccount(extraDataType, custBankAccount, custEWalletAccount) {  
  switch (extraDataType) {    case 0: // none      return ''  
    case 1: // bankCard      if (!custBankAccount) throw new Error('请选择银行卡')  
      return custBankAccount  
    case 2: // eWallet      if (!custEWalletAccount) throw new Error('请选择电子钱包')  
      return custEWalletAccount  
    case 3: // bankCardOrEWallet      if (!custEWalletAccount && !custBankAccount)        throw new Error('请选择银行卡或电子钱包')  
      return custEWalletAccount || custBankAccount  // 优先电子钱包  
  
    case 4: // loadCard      return ''  // code/serial 在其他地方验证  
  
    default:      return ''  }}  
```  
  
---  
  
## 四、业务流程  
  
### 在线存款流程  
  
```  
用户选择支付方式  
  ↓【sysId 模式】选择银行 → 更新 minAmount/maxAmount【groupId 模式】选择支付组 → 更新 minAmount/maxAmount  ↓根据 extraDataType 显示对应字段：  
  - none (0): 不显示额外字段  
  - bankCard (1): 显示银行卡选择  
  - eWallet (2): 显示电子钱包选择  
  - bankCardOrEWallet (3): 显示银行卡或电子钱包选择  
  - loadCard (4): 显示卡号和序列号输入框  
  ↓用户输入金额并验证：  
  - amount >= minAmount  - amount <= maxAmount  ↓提交表单 → 打开新窗口 /payment-launcher  ↓调用创建在线存款接口，传入：  
  - amount  - sysId (如果有)  
  - groupId  - payAccount (根据 extraDataType)  - code, serial (如果是 TopUpCard)  - depositType  ↓后端返回：{ transId, mode, url, formData }   
  ↓子窗口根据 mode 处理：  
  - mode=1: 创建表单并自动提交  
  - mode=2: 重定向到 URL  - mode=3: 显示 QR Code 或关闭窗口  
```  
  

  
---  
  
## 五、其他业务规则  
  
```  
  
### 错误处理机制  
  
#### Popup 被拦截  
```typescript  
const newWindow = window.open(`/${langId}/payment-launcher`, '_blank')  
if (!newWindow || newWindow.closed) {  
  throw new Error('Popup blocked')}  
```  
