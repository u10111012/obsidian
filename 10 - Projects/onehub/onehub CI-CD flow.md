```mermaid
flowchart TB

  

subgraph "GitLab CI/CD Pipeline"

A1["Commit to UAT / PRD Branch"]

  

subgraph "Build Stage"

B1["build-adminsite\nBackend"]

B2["build-adminweb\nFrontend"]

  

A1 --> B1

A1 --> B2

end

  

subgraph "Push to ECR"

C1[("ECR Repo\nbackend/onehub-adminsite")]

C2[("ECR Repo\nfrontend/onehub-adminweb")]

B1 --> C1

B2 --> C2

end

  

subgraph "Deploy Stage"

D1["deploy-onehub-uat-adminsite\nUAT"]

D2["deploy-onehub-prod-adminsite\nPRD"]

  

D3["deploy-onehub-uat-adminweb\nUAT"]

D4["deploy-onehub-prod-adminweb\nPRD"]

  

C1 --> D1

C1 --> D2

C2 --> D3

C2 --> D4

end

end

  

%% Kubernetes deployment

subgraph "K8s Cluster (EKS)"

subgraph "Namespace: api"

K1["Deployment\onehub-adminsite\nBackend\nvalues.12bet.prod.yaml"]

end

  

subgraph "Namespace: frontend"

K2["Deployment\onehub-adminweb\nFrontend\nvalues.12bet.prod.yaml"]

end

end

  

%% Process connections

D1 --> K1

D2 --> K1

D3 --> K2

D4 --> K2

  

%% Helm Chart

subgraph "Helm Chart"

H1["onehub-adminsite\nChart.yaml"]

H2["onehub-adminweb\nChart.yaml"]

end

  

H1 --> K1

H2 --> K2