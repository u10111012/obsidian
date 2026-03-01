# 📬 Gmail 过滤器设置指南

> 根据收件箱扫描结果整理，共分 5 组过滤规则
> 建议动作：**跳过收件箱 + 自动归档（Skip Inbox & Archive）**

---

## 🛠️ 如何建立过滤器（3 步骤）

1. 打开 Gmail → 右上角齿轮 ⚙️ → **「查看所有设置」**
2. 点选顶部 **「过滤器和屏蔽的地址」** → **「建立新的过滤条件」**
3. 在 **「寄件人」** 栏贴入下方的过滤条件 → 点「用此搜索条件建立过滤条件」
4. 勾选 **「跳过收件箱（封存）」** + **「将其标记为已读」** → 点「建立过滤条件」

---

## 📰 第 1 组：电子报 / Newsletters

> **贴入「寄件人」栏的条件：**

```
from:(news@daily.therundown.ai OR lukatw@substack.com OR bytebytego@substack.com OR matt@aihero.dev OR tyler@ui.dev OR newsletters@medium.com OR noreply@medium.com OR marc@frontendmasters.com OR hello@ethglobal.com OR no-reply@connect.etoro.com OR hello@ollama.com OR contact@tobiehuang.com OR ithelp@mail.ems.ithome.com.tw)
```

涵盖发件人：The Rundown AI、Luka 电子报、ByteByteGo、AI Hero、Tyler Fireship、Medium、Frontend Masters、ETHGlobal、eToro、Ollama、偷偷来信、iT邦帮忙

---

## 🛒 第 2 组：促销 / 购物 / 旅游

> **贴入「寄件人」栏的条件：**

```
from:(hello@students.udemy.com OR Coursera@m.learn.coursera.org OR no-reply@sender.skyscanner.com OR noreply@notification.tigerairtw.com OR Trip.com@newsletter.trip.com OR no-reply@e.bluehost.com OR newsletter@p.indiegogo.com OR noreply@nedm.asus.com OR no-reply@asuswebstorage.com OR caleb@calebcurry.com OR kevin@mail.nomadforless.com OR service@email-mc.firstrade.com OR discover@airbnb.com)
```

涵盖：Udemy、Coursera、Skyscanner、台湾虎航、Trip.com、Bluehost、Indiegogo、ASUS、CodeBreakthrough、Airbnb

---

## 🏦 第 3 组：台湾银行 / 金融促销（排除交易通知）

> **贴入「寄件人」栏的条件：**

```
from:(service@mailhunter.cathaylife.com.tw OR service@news.mybank.com.tw OR marketing@emarketing.fbs.com.tw OR service@edm2.cathaysec.com.tw OR esun@esunsec.com.tw OR no-reply@edm.linebank.com.tw OR bank.csc@inedm.ctbcbank.com OR service@mhu.taipeifubon.com.tw)
```

涵盖：国泰人寿（活动信）、国泰世华银行（问卷）、富邦证券、国泰综合证券、玉山证券、LINE Bank 促销、中国信托、台北富邦银行

> ⚠️ **保留不过滤**：以下是重要银行通知，不要过滤
> - 富邦信用卡消费通知（`creditcard_center@dfm.taipeifubon.com.tw`）
> - 玉山银行帐务通知（`Service@info.esunbank.com`）
> - 国泰人寿保价通知（`service@bill.cathaylife.com.tw`）
> - 国泰世华银行 CUBE App 登入通知（`webservice@cathaybk.com.tw`）

---

## 🔔 第 4 组：产品更新 / 系统通知

> **贴入「寄件人」栏的条件：**

```
from:(noreply@email.openai.com OR Windowsinsiderprogram@e-mails.microsoft.com OR team@learn.mail.monday.com OR noreply@skool.com OR friendupdates@facebookmail.com OR no-reply+tw@pairs.lv)
```

涵盖：ChatGPT 产品更新、Windows Insider、Monday.com、Skool (AI Automation Society)、Facebook 通知、Pairs

> ⚠️ **保留不过滤**：LinkedIn 职缺配对（`jobalerts-noreply@linkedin.com`）— 如果你还在找工作，建议保留

---

## 🚗 第 5 组：Uber 推广信

> **贴入「寄件人」栏的条件：**

```
from:(uber@uber.com OR uberone@uber.com OR uber.taiwan@uber.com)
```

> ⚠️ 如果你需要 Uber Eats 的订单确认，可改为加上条件：
> `from:uber@uber.com subject:-(receipt OR "your order")`，只过滤非收据邮件

---

## ✅ 保留不过滤的重要邮件

| 发件人 | 说明 |
|--------|------|
| `billing@jetbrains.com`, `sales@jetbrains.com` | JetBrains 每月发票 |
| `invoice+statements@mail.anthropic.com` | Claude Pro 收据 |
| `noreply@tax.openai.com` | ChatGPT Plus 统一发票 |
| `invoice+statements+*@stripe.com` | Zeabur 每月收据 |
| `payments-noreply@google.com` | Google Cloud 帐单 |
| `creditcard_center@dfm.taipeifubon.com.tw` | 富邦信用卡消费通知 |
| `Service@info.esunbank.com` | 玉山银行帐务通知 |
| `service@bill.cathaylife.com.tw` | 国泰人寿保价通知 |
| `webservice@cathaybk.com.tw` | 国泰世华 CUBE App 通知 |
| `no-reply@accounts.google.com` | Google 安全通知 |
| `noreply@github.com` | GitHub 安全 / 权限通知 |

---

## 💡 快速批量建立建议

建立过滤器时，可以一次把**同一类**全部贴进去，Gmail 支持 `OR` 运算，一条规则可以处理多个发件人，无须一个一个分别设定。

每组建立完成后，Gmail 会询问是否要**套用到现有邮件**，建议勾选，这样旧邮件也会一并归档。
