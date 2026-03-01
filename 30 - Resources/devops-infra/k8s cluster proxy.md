```mermaid
sequenceDiagram

participant AdminWeb as AdminWeb Pod<br/>(frontend namespace)

participant DNS as Kubernetes DNS<br/>(CoreDNS)

participant Service as Service: onehub-adminsite<br/>(api namespace)

participant Pod as OneHub AdminSite Pod<br/>(api namespace)

  

Note over AdminWeb: nginx config:<br/>proxy_pass http://onehub-adminsite.api:80

  

AdminWeb->>DNS: 解析 onehub-adminsite.api

DNS-->>AdminWeb: 返回 Service ClusterIP<br/>(例如: 10.100.50.123)

  

AdminWeb->>Service: HTTP 請求到 10.100.50.123:80

Note over Service: Service 配置:<br/>port: 80 (接收)<br/>targetPort: 5075 (轉發)

  

Service->>Pod: 轉發請求到 Pod IP:5075<br/>(例如: 10.244.1.45:5075)

  

Note over Pod: Container 內部:<br/>.NET Core App<br/>監聽 0.0.0.0:5075

  

Pod-->>Service: HTTP 回應

Service-->>AdminWeb: HTTP 回應