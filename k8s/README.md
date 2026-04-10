# Kubernetes 部署说明

## 快速部署

### 前置条件
- Kubernetes 1.24+
- kubectl 已配置集群访问
- 私有镜像仓库（或使用公开镜像）

### 部署步骤

1. **创建命名空间和资源**

```bash
kubectl apply -f aiagent-deployment.yaml
```

2. **构建并推送镜像**

```bash
# Backend
docker build -t registry.example.com/aiagent/backend:latest ./backend
docker push registry.example.com/aiagent/backend:latest

# Frontend
docker build -t registry.example.com/aiagent/frontend:latest ./frontend
docker push registry.example.com/aiagent/frontend:latest
```

3. **修改镜像地址**

编辑 `aiagent-deployment.yaml`，将 `registry.example.com/aiagent/backend:latest`
替换为实际镜像地址。

4. **修改密钥**

```bash
kubectl patch secret aiagent-secrets -n aiagent \
  --type=json \
  -p='[{"op":"replace","path":"/stringData/DB_PASSWORD","value":"your-strong-password"}]'
```

5. **验证部署**

```bash
kubectl get pods -n aiagent
kubectl get svc -n aiagent
kubectl get hpa -n aiagent
```

6. **配置 Ingress**

确保已安装 Nginx Ingress Controller：
```bash
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.8.0/deploy.yaml
```

## 架构说明

```
                    ┌─────────────────────────────────────┐
                    │            Ingress Controller         │
                    │        (Nginx, SSL 终止)              │
                    └──────┬──────────────────┬────────────┘
                           │                  │
                    ┌─────▼──────┐    ┌─────▼──────┐
                    │  Frontend   │    │   Backend   │
                    │  (×2, HPA)  │    │ (×2~10, HPA)│
                    └─────────────┘    └──────┬───────┘
                                               │
                              ┌────────────────┼────────────────┐
                              │                │                │
                        ┌─────▼─────┐   ┌────▼─────┐   ┌────▼────┐
                        │ PostgreSQL │   │  Redis   │   │  Nacos  │
                        │  (Stateful)│   │          │   │(可选, A2A)│
                        └───────────┘   └──────────┘   └─────────┘
```

## HPA 自动伸缩

- **最小副本**：2（保障可用性）
- **最大副本**：10（防止资源耗尽）
- **触发条件**：
  - CPU 平均利用率 > 70%
  - 内存平均利用率 > 80%

## 生产环境注意事项

1. **PostgreSQL**：建议改用云托管数据库（RDS、Cloud SQL），K8s StatefulSet 仅适合开发/测试
2. **镜像仓库**：生产必须使用私有仓库
3. **TLS 证书**：取消 Ingress yaml 中的 TLS 注释
4. **Secrets**：使用 Vault、AWS Secrets Manager 或云 KMS 管理密钥
5. **资源限制**：根据实际负载调整 CPU/内存限制
6. **监控**：建议接入 Prometheus + Grafana
