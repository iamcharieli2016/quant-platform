# 量化交易平台部署指南

## 系统要求

### 硬件要求
- **CPU**: 至少 4 核，推荐 8 核以上
- **内存**: 至少 16GB，推荐 32GB 以上
- **存储**: 至少 100GB SSD，推荐 500GB 以上
- **网络**: 稳定的高速网络连接

### 软件要求
- **操作系统**: Linux (Ubuntu 20.04+ / CentOS 8+) 或 macOS
- **Docker**: 20.10+
- **Docker Compose**: 2.0+
- **Git**: 2.25+

## 快速部署

### 1. 克隆代码仓库
```bash
git clone https://github.com/your-repo/quant-platform.git
cd quant-platform
```

### 2. 配置环境变量
复制环境变量模板并修改：
```bash
cp .env.example .env
```

编辑 `.env` 文件，设置必要的配置：
```env
# 数据库配置
DATABASE_URL=postgresql://quant_user:quant_password@postgres:5432/quant_platform
REDIS_URL=redis://:quant_redis_password@redis:6379/0

# API密钥
SECRET_KEY=your-very-secret-key-here
TUSHARE_TOKEN=your-tushare-token-here

# Kafka配置
KAFKA_BOOTSTRAP_SERVERS=kafka:9092

# 环境设置
ENVIRONMENT=production
DEBUG=false
```

### 3. 启动服务
```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

### 4. 验证部署
访问以下地址验证服务是否正常：
- **前端应用**: http://localhost
- **后端API**: http://localhost/api/docs
- **Grafana监控**: http://localhost/grafana (admin/admin)
- **Kafka UI**: http://localhost/kafka-ui
- **Flink UI**: http://localhost/flink
- **Jupyter**: http://localhost/jupyter

## 详细部署步骤

### 数据库初始化

#### PostgreSQL + TimescaleDB
数据库会自动初始化，如需手动操作：
```bash
# 连接到PostgreSQL
docker-compose exec postgres psql -U quant_user -d quant_platform

# 验证TimescaleDB扩展
CREATE EXTENSION IF NOT EXISTS timescaledb;
\dx
```

#### Redis缓存
```bash
# 测试Redis连接
docker-compose exec redis redis-cli -a quant_redis_password ping
```

### 消息队列配置

#### Kafka主题创建
```bash
# 创建必要的Kafka主题
docker-compose exec kafka kafka-topics --create \
  --topic market-data \
  --bootstrap-server localhost:9092 \
  --partitions 6 \
  --replication-factor 1

docker-compose exec kafka kafka-topics --create \
  --topic trading-signals \
  --bootstrap-server localhost:9092 \
  --partitions 3 \
  --replication-factor 1
```

### Flink作业部署

#### 构建Flink作业
```bash
cd stream-processing
mvn clean package
```

#### 提交作业到Flink集群
```bash
# 将JAR文件复制到Flink容器
docker cp target/stream-processing-1.0.0.jar quant-flink-jobmanager:/opt/flink/usrlib/

# 提交作业
curl -X POST http://localhost:8081/jars/upload \
  -H "Content-Type: multipart/form-data" \
  -F "jarfile=@target/stream-processing-1.0.0.jar"
```

### 监控配置

#### Prometheus指标收集
```bash
# 验证Prometheus配置
curl http://localhost:9090/api/v1/targets

# 查看指标
curl http://localhost:9090/api/v1/label/__name__/values
```

#### Grafana仪表板
1. 访问 http://localhost/grafana
2. 使用默认凭据登录 (admin/admin)
3. 导入预配置的仪表板模板
4. 配置数据源连接

### SSL证书配置（生产环境）

#### 生成自签名证书（测试用）
```bash
mkdir -p nginx/ssl
cd nginx/ssl

# 生成私钥
openssl genrsa -out key.pem 2048

# 生成证书签名请求
openssl req -new -key key.pem -out cert.csr

# 生成自签名证书
openssl x509 -req -days 365 -in cert.csr -signkey key.pem -out cert.pem
```

#### Let's Encrypt证书（生产用）
```bash
# 安装Certbot
docker run -it --rm \
  -v /etc/letsencrypt:/etc/letsencrypt \
  -v /var/lib/letsencrypt:/var/lib/letsencrypt \
  certbot/certbot certonly --webroot \
  --webroot-path=/var/www/html \
  --email your-email@example.com \
  --agree-tos \
  --no-eff-email \
  -d your-domain.com
```

## 性能调优

### Docker资源限制
```yaml
# docker-compose.yml
services:
  backend:
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 4G
        reservations:
          cpus: '1.0'
          memory: 2G
```

### 数据库优化
```sql
-- 创建索引优化查询性能
CREATE INDEX CONCURRENTLY idx_market_data_symbol_timestamp
ON market_data(symbol, timestamp DESC);

CREATE INDEX CONCURRENTLY idx_trades_user_id_timestamp
ON trades(user_id, created_at DESC);

-- 配置TimescaleDB压缩
SELECT add_compression_policy('market_data', INTERVAL '7 days');
```

### Flink调优
```yaml
# flink-conf.yaml
jobmanager.memory.process.size: 2048m
taskmanager.memory.process.size: 4096m
taskmanager.numberOfTaskSlots: 4
parallelism.default: 12
```

## 备份与恢复

### 数据库备份
```bash
# 自动备份脚本
#!/bin/bash
BACKUP_DIR="/backup/postgres"
DATE=$(date +%Y%m%d_%H%M%S)

docker-compose exec -T postgres pg_dump -U quant_user quant_platform | \
  gzip > $BACKUP_DIR/quant_platform_$DATE.sql.gz

# 保留最近30天的备份
find $BACKUP_DIR -name "*.sql.gz" -mtime +30 -delete
```

### Redis备份
```bash
# Redis持久化配置已在docker-compose中设置
# 备份RDB文件
docker-compose exec redis redis-cli -a quant_redis_password SAVE
docker cp quant-redis:/data/dump.rdb /backup/redis/
```

## 安全加固

### 网络安全
```bash
# 配置防火墙
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw enable
```

### 服务安全
```yaml
# docker-compose.yml
services:
  postgres:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/postgres_password
    secrets:
      - postgres_password

secrets:
  postgres_password:
    file: ./secrets/postgres_password.txt
```

### 监控告警
```yaml
# docker-compose.yml
services:
  alertmanager:
    image: prom/alertmanager:latest
    volumes:
      - ./monitoring/alertmanager/config.yml:/etc/alertmanager/config.yml
    command:
      - '--config.file=/etc/alertmanager/config.yml'
      - '--storage.path=/alertmanager'
```

## 故障排除

### 常见问题

#### 1. 容器启动失败
```bash
# 查看详细错误信息
docker-compose logs [service-name]

# 检查端口冲突
netstat -tulpn | grep :[port-number]
```

#### 2. 数据库连接问题
```bash
# 测试数据库连接
docker-compose exec backend python -c "
import psycopg2
try:
    conn = psycopg2.connect('$DATABASE_URL')
    print('Database connection successful')
except Exception as e:
    print(f'Connection failed: {e}')
"
```

#### 3. Kafka连接问题
```bash
# 测试Kafka连接
docker-compose exec kafka kafka-topics --list --bootstrap-server localhost:9092
```

#### 4. Flink作业失败
```bash
# 查看Flink日志
docker-compose exec jobmanager cat /opt/flink/log/flink-*-jobmanager-*.log

# 检查作业状态
curl http://localhost:8081/jobs
```

### 性能监控
```bash
# 系统资源监控
docker stats

# 容器日志监控
docker-compose logs -f --tail=100

# 数据库性能
docker-compose exec postgres psql -U quant_user -d quant_platform -c "
SELECT * FROM pg_stat_activity;
SELECT * FROM pg_stat_database WHERE datname = 'quant_platform';
"
```

## 升级维护

### 滚动升级
```bash
# 拉取最新镜像
docker-compose pull

# 滚动更新服务
docker-compose up -d --no-deps backend
docker-compose up -d --no-deps frontend
```

### 数据库迁移
```bash
# 运行数据库迁移
docker-compose exec backend alembic upgrade head

# 验证迁移
docker-compose exec backend alembic current
```

## 支持信息

### 服务端口映射
| 服务 | 端口 | 描述 |
|------|------|------|
| Nginx | 80/443 | 反向代理 |
| Frontend | 3000 | React应用 |
| Backend | 8000 | FastAPI服务 |
| PostgreSQL | 5432 | 数据库 |
| Redis | 6379 | 缓存 |
| Kafka | 9093 | 消息队列 |
| Flink | 8081 | 流处理 |
| Grafana | 3001 | 监控仪表板 |
| Prometheus | 9090 | 指标收集 |
| Jupyter | 8888 | 分析环境 |

### 日志位置
```bash
# Docker容器日志
docker-compose logs [service-name]

# 应用日志（容器内）
# /app/logs/ 目录

# 系统日志
journalctl -u docker.service
```

### 获取更多帮助
- 查看项目文档: `/docs`
- 提交Issue: GitHub Issues
- 联系维护团队: support@quantplatform.com