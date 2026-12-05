## Background

### API金鑰使用說明:
- TDX平臺現階段開放每位會員最多建立三把API金鑰，每把API金鑰由一組Client Id和Client Secret所組成。
- 每把API金鑰呼叫次數限制將視訂閱的方案而有所不同，各個方案的存取頻率限制說明請參考訂閱收費。
- TDX平臺API採OIDC Client Credential機制進行身分驗證，程式介接範例可參考 範例程式碼。


### MQTT金鑰使用說明:
- 連線MQTT服務時，需使用ClientId、帳號、密碼進行身份驗證。
- 驗證成功後可訂閱所需的資料服務主題(Topic)，當資料有更新時即會收到最新資料。
- MQTT使用方式可參考 MQTT範例程式碼。

### API setting
From local, the Client ID and APP key are set in environment variables:
```shell
TDX_APP_KEY=xxx
TDX_APP_ID=xxx
```

## Appendix
- API Service Info: https://tdx.transportdata.tw/api-service/swagger
- API Sample Code: https://github.com/tdxmotc/SampleCode/blob/master/Python3/auth_TDX.py
- API Key Info: https://tdx.transportdata.tw/user/dataservice/key

