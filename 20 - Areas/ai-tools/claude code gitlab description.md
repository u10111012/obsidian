*流程*
1. 先在 SRE gitlab-ci-configs 專案新增 stage (claude-code-ai) 
2. 修改 gitlab-ci.yml 
    * 安裝 claude code  (npm install -g @anthropic-ai/claude-code)
    * 在專案下創建 Access token (建議是在 group 的底下添加，這樣就不用每個專案都設定) 他對應到的是 GITLAB_API_TOKEN 
    * 產生 result 後他會去打 gitlab 的 api 寫回當前的 MR 
      *注意* ：rule 的 CI_PIPELINE_SOURCE 需對好
3. 設定 n8n 
     * 比較重要的會是 get gitlab pipline (拿到綁定該專案的 webhook 資訊並傳送 response 回當前 MR )
     * trigger pipeline 送相關參數 trigger gitlab 的當前 MR pipeline 

*** 注意事項
Gitlab 設定
1. 註冊 access token --> 給 claude code 觸發
2. webhook --> n8n 的 webhook 設定
3. ci/cd 裡 trigger pipeline token 

下ㄧ步 ：
1. /claude 去異動相關 code 並發 MR 




