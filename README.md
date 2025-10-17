# 量化交易平台 (Quant Platform)

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![React](https://img.shields.io/badge/react-18+-blue.svg)](https://reactjs.org/)
[![Flink](https://img.shields.io/badge/flink-1.17+-orange.svg)](https://flink.apache.org/)
[![Docker](https://img.shields.io/badge/docker-20+-blue.svg)](https://www.docker.com/)

## 项目简介

这是一个基于现代云原生技术栈构建的企业级量化交易平台，提供从数据收集、策略开发、回测分析到实时交易的全流程解决方案。平台采用微服务架构，支持高并发、低延迟的实时数据处理和事件驱动回测引擎。

### ✨ 核心特性

- **实时数据处理**: 基于Apache Flink的毫秒级流处理引擎
- **多源数据整合**: 集成Tushare Pro API，支持A股全市场数据
- **智能策略引擎**: 事件驱动的回测系统，支持复杂交易策略
- **可视化分析**: React + TypeScript构建的现代化前端界面
- **云原生部署**: Docker + Kubernetes支持弹性扩展
- **实时监控**: Grafana + Prometheus全方位系统监控
- **高性能**: PostgreSQL + TimescaleDB + Redis分层存储架构

## 🏗️ 系统架构

### 技术栈

| 层级 | 技术 | 用途 |
|------|------|------|
| **前端** | React 18 + TypeScript + Ant Design | 现代化用户界面 |
| **后端** | FastAPI + Python 3.11 | 高性能API服务 |
| **数据库** | PostgreSQL + TimescaleDB | 时序数据存储 |
| **缓存** | Redis | 会话和热点数据缓存 |
| **消息队列** | Apache Kafka | 事件流处理 |
| **流处理** | Apache Flink | 实时数据流处理 |
| **监控** | Grafana + Prometheus | 系统监控和告警 |
| **容器化** | Docker + Docker Compose | 服务容器化 |
| **反向代理** | Nginx | 负载均衡和SSL终端 |

### 架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                           用户界面层                                 │
├─────────────────────────────────────────────────────────────────────┤
│  React + TypeScript + Ant Design                                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │   Dashboard  │  │ Strategies  │  │  Backtests  │  │  Portfolio  │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         API网关层 (Nginx)                           │
│  - 负载均衡  - 限流  - 认证  - SSL终端  - CORS处理                  │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         应用服务层 (FastAPI)                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │     Auth     │  │  Strategies  │  │  Backtests  │  │  Portfolio  │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │  Market Data │  │   Orders     │  │  Analytics  │  │   WebSocket  │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    消息队列层 (Apache Kafka)                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │ Market Data │  │Trading Signals│  │ Order Updates│  │Risk Alerts │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    流处理层 (Apache Flink)                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │  Technical  │  │   Trading   │  │   Risk      │  │  Portfolio  │ │
│  │ Indicators  │  │   Signals   │  │ Monitoring  │  │ Valuation   │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     数据存储层                                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │ PostgreSQL  │  │ TimescaleDB │  │    Redis    │  │   MinIO     │ │
│  │  (主数据)   │  │  (时序数据)  │  │  (缓存)     │  │ (文件存储)  │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 前置要求

- Docker 20.10+
- Docker Compose 2.0+
- Git 2.25+
- 8GB+ RAM (推荐16GB+)
- 50GB+ 可用磁盘空间

### 1. 克隆项目

```bash
git clone https://github.com/your-repo/quant-platform.git
cd quant-platform
```

### 2. 环境配置

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑配置文件
nano .env  # 或使用您喜欢的编辑器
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

### 4. 访问应用

- **主应用**: http://localhost
- **API文档**: http://localhost/api/docs
- **监控仪表板**: http://localhost/grafana (admin/admin)
- **Kafka管理**: http://localhost/kafka-ui
- **Flink UI**: http://localhost/flink

## 📖 使用指南

### 基本功能

#### 1. 数据管理
- 实时市场数据获取和存储
- 历史数据回测和分析
- 多源数据整合和清洗

#### 2. 策略开发
- Python策略脚本编写
- 事件驱动回测引擎
- 多维度策略评估

#### 3. 回测分析
- 历史数据回测
- 性能指标计算
- 风险分析和可视化

#### 4. 实时监控
- 投资组合实时跟踪
- 交易信号实时推送
- 系统性能监控

### API使用示例

```python
import requests

# 登录获取token
response = requests.post('http://localhost/api/v1/auth/login', json={
    'username': 'admin',
    'password': 'admin'
})
token = response.json()['data']['access_token']

# 获取市场数据
headers = {'Authorization': f'Bearer {token}'}
response = requests.get('http://localhost/api/v1/market/stocks', headers=headers)
stocks = response.json()['data']

# 创建策略
strategy_data = {
    'name': '双均线策略',
    'description': '基于5日和20日均线的交叉策略',
    'type': 'momentum',
    'code': 'def strategy(data):...',
    'parameters': {'short_window': 5, 'long_window': 20}
}
response = requests.post('http://localhost/api/v1/strategies',
                        json=strategy_data, headers=headers)
```

## 🏗️ 开发指南

### 项目结构

```
quant-platform/
├── backend/                    # 后端API服务
│   ├── app/
│   │   ├── api/               # API路由
│   │   ├── core/              # 核心配置
│   │   ├── models/            # 数据模型
│   │   ├── services/          # 业务逻辑
│   │   └── utils/             # 工具函数
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                   # 前端React应用
│   ├── src/
│   │   ├── components/        # React组件
│   │   ├── pages/             # 页面组件
│   │   ├── services/          # API服务
│   │   ├── store/             # Redux状态管理
│   │   └── utils/             # 工具函数
│   ├── package.json
│   └── Dockerfile
├── stream-processing/          # Flink流处理
│   ├── src/main/java/
│   │   └── com/quantplatform/flink/
│   │       ├── models/        # 数据模型
│   │       ├── functions/     # 处理函数
│   │       └── StreamingJob.java
│   └── pom.xml
├── monitoring/                 # 监控配置
│   ├── grafana/               # Grafana仪表板
│   └── prometheus/            # Prometheus配置
├── analysis/                   # Jupyter分析环境
│   ├── notebooks/             # 分析笔记本
│   └── requirements.txt
├── nginx/                      # Nginx配置
├── docs/                       # 项目文档
├── docker-compose.yml          # Docker编排
└── README.md
```

### 开发环境设置

#### 后端开发
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 运行开发服务器
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### 前端开发
```bash
cd frontend
npm install
npm start
```

#### Flink开发
```bash
cd stream-processing
mvn clean package
```

### 代码规范

- 遵循PEP 8 (Python)
- 遵循ESLint规则 (JavaScript/TypeScript)
- 使用类型注解
- 编写单元测试
- 添加文档字符串

## 🔧 配置说明

### 环境变量

| 变量名 | 描述 | 默认值 |
|--------|------|--------|
| `DATABASE_URL` | PostgreSQL连接字符串 | `postgresql://user:pass@localhost:5432/quant_platform` |
| `REDIS_URL` | Redis连接字符串 | `redis://localhost:6379/0` |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka服务器地址 | `localhost:9092` |
| `SECRET_KEY` | JWT密钥 | 随机生成 |
| `TUSHARE_TOKEN` | Tushare API令牌 | 必需 |

### 数据库配置

#### PostgreSQL优化
```sql
-- 创建索引
CREATE INDEX CONCURRENTLY idx_market_data_symbol_timestamp
ON market_data(symbol, timestamp DESC);

-- 配置TimescaleDB压缩
SELECT add_compression_policy('market_data', INTERVAL '7 days');
```

#### Redis配置
```bash
# 内存优化
maxmemory 2gb
maxmemory-policy allkeys-lru

# 持久化配置
save 900 1
save 300 10
save 60 10000
```

## 📊 性能优化

### 数据库优化
- 使用TimescaleDB进行时间序列数据压缩
- 合理创建索引优化查询性能
- 实施数据分区策略

### 缓存策略
- Redis缓存热点数据
- 数据库查询结果缓存
- API响应缓存

### 流处理优化
- Flink并行度调优
- 内存管理优化
- 检查点策略配置

### 前端优化
- 组件懒加载
- 虚拟滚动
- 数据分页加载

## 🔒 安全考虑

### 认证授权
- JWT令牌认证
- 角色权限管理
- API访问频率限制

### 数据安全
- 敏感数据加密
- 数据库连接加密
- API传输加密

### 系统安全
- Docker容器安全
- 网络安全配置
- 日志审计

## 🧪 测试

### 单元测试
```bash
# 后端测试
cd backend
pytest -v

# 前端测试
cd frontend
npm test
```

### 集成测试
```bash
# 启动测试环境
docker-compose -f docker-compose.test.yml up

# 运行集成测试
python -m pytest tests/integration/
```

### 性能测试
```bash
# 使用locust进行压力测试
locust -f tests/performance/locustfile.py --host=http://localhost
```

## 📈 监控与告警

### 系统监控
- **Prometheus**: 指标收集
- **Grafana**: 可视化仪表板
- **AlertManager**: 告警管理

### 关键指标
- API响应时间
- 数据库查询性能
- 系统资源使用率
- 交易延迟

### 告警规则
- 服务不可用
- 高错误率
- 资源使用率过高
- 数据延迟异常

## 🔧 故障排除

### 常见问题

#### 1. 容器启动失败
```bash
# 查看详细日志
docker-compose logs [service-name]

# 检查端口冲突
netstat -tulpn | grep :[port]
```

#### 2. 数据库连接问题
```bash
# 测试连接
docker-compose exec postgres pg_isready -U quant_user
```

#### 3. Flink作业失败
```bash
# 查看Flink日志
docker-compose exec jobmanager cat /opt/flink/log/flink-*.log
```

### 性能问题诊断
- 使用慢查询日志分析数据库性能
- 监控系统资源使用情况
- 分析API响应时间分布

## 🚀 部署

### 生产环境部署

#### Docker部署
```bash
# 生产环境配置
docker-compose -f docker-compose.prod.yml up -d
```

#### Kubernetes部署
```bash
# 应用Kubernetes配置
kubectl apply -f k8s/
```

### 备份策略
- 数据库定期备份
- Redis数据持久化
- 配置文件备份

### 升级策略
- 滚动升级
- 蓝绿部署
- 数据库迁移

## 🤝 贡献指南

### 开发流程
1. Fork项目仓库
2. 创建功能分支 (`git checkout -b feature/amazing-feature`)
3. 提交变更 (`git commit -m 'Add some amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 创建Pull Request

### 代码规范
- 遵循PEP 8 (Python)
- 遵循ESLint规则 (JavaScript/TypeScript)
- 编写单元测试
- 更新文档

## 📄 许可证

本项目采用MIT许可证 - 详情请查看 [LICENSE](LICENSE) 文件。

## 🙏 致谢

- [Tushare Pro](https://tushare.pro/) - 提供高质量金融数据
- [Apache Flink](https://flink.apache.org/) - 流处理引擎
- [FastAPI](https://fastapi.tiangolo.com/) - 现代Web框架
- [React](https://reactjs.org/) - 前端框架
- [Ant Design](https://ant.design/) - UI组件库

## 📞 支持

- 📧 邮箱: support@quantplatform.com
- 💬 Discord: [加入社区](https://discord.gg/quantplatform)
- 📚 文档: [项目Wiki](https://github.com/your-repo/quant-platform/wiki)
- 🐛 问题报告: [GitHub Issues](https://github.com/your-repo/quant-platform/issues)

---

**⭐ 如果这个项目对您有帮助，请给它一个星标！**