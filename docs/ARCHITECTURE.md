# 量化集成设施系统架构

## 系统概述

本系统是一个基于微服务架构的量化交易平台，提供数据采集、策略回测、实时计算、可视化展示等完整功能。

## 技术栈

### 数据层
- **PostgreSQL + TimescaleDB**: 时序数据存储，支持高频数据的高效存储和查询
- **Redis**: 缓存层，用于热点数据缓存和会话管理
- **分布式文件系统**: 历史数据文件存储

### 实时计算层（重要更新）
- **Apache Flink**: 流处理引擎，支持复杂事件处理和实时风控
- **Kafka**: 消息队列，作为Flink的数据源和数据Sink
- **Pandas/Numpy**: 实时指标计算和特征提取

### 批处理计算层
- **Apache Spark**: 大规模历史数据分析
- **Dask**: Python分布式计算框架
- **Celery**: 异步任务队列

### 回测引擎
- **事件驱动架构**: 基于 Backtesting.py 的自建回测引擎
- **高性能计算**: 支持多策略并行回测

### 可视化
- **Grafana**: 监控和指标展示
- **自研 Dashboard**: React + TypeScript 实现的前端界面

### 部署
- **Docker**: 容器化部署
- **Kubernetes**: 容器编排和管理

## 为什么选择Flink而非Spark Streaming？

### 1. 延迟性能
- **Flink**: 真正的流处理，毫秒级延迟
- **Spark Streaming**: 微批处理，秒级延迟
- **量化场景**: 高频交易需要毫秒级响应

### 2. 状态管理
- **Flink**: 强大的状态管理，支持复杂的状态操作
- **Spark Streaming**: 有限的状态管理能力
- **量化场景**: 需要维护复杂的交易状态和持仓信息

### 3. 容错机制
- **Flink**: Exactly-once语义，保证数据不丢失不重复
- **Spark Streaming**: At-least-once语义，可能重复处理
- **量化场景**: 交易数据必须精确处理，不能重复计算盈亏

### 4. 复杂事件处理(CEP)
- **Flink**: 内置CEP库，支持复杂模式匹配
- **Spark Streaming**: 需要额外开发CEP功能
- **量化场景**: 需要识别K线形态、技术指标组合等复杂模式

### 5. 窗口操作
- **Flink**: 灵活的窗口机制，支持事件时间和处理时间
- **Spark Streaming**: 窗口功能相对简单
- **量化场景**: 需要各种时间窗口计算技术指标

## 系统架构图

```
┌─────────────────────────────────────────────────────────────┐
│                     前端层 (Frontend)                        │
├─────────────────────────────────────────────────────────────┤
│  React + TypeScript Dashboard  │      Grafana Dashboard     │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     API网关层 (API Gateway)                  │
├─────────────────────────────────────────────────────────────┤
│              FastAPI + JWT Authentication                  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     实时流处理层 (Flink Stream Processing)    │
├─────────────────────────────────────────────────────────────┤
│  实时风控 │ 指标计算 │ 模式识别 │ 事件处理 │ 状态管理       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     业务服务层 (Microservices)               │
├─────────────────────────────────────────────────────────────┤
│ 数据采集服务 │ 回测引擎服务 │ 批处理服务 │ 策略管理服务 │ 用户服务 │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     消息队列层 (Message Queue)               │
├─────────────────────────────────────────────────────────────┤
│              Apache Kafka (数据总线)                        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     数据层 (Data Layer)                     │
├─────────────────────────────────────────────────────────────┤
│  PostgreSQL+TimescaleDB  │  Redis  │  分布式文件系统       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     基础设施层 (Infrastructure)              │
├─────────────────────────────────────────────────────────────┤
│        Docker + Kubernetes + CI/CD Pipeline                │
└─────────────────────────────────────────────────────────────┘
```

## 核心组件详细设计

### 1. 实时流处理架构 (Flink)

#### 数据源
```
Tushare API → Kafka Topic: market-data → Flink Job → 实时处理
```

#### Flink作业设计
- **MarketDataStreamJob**: 实时行情数据处理
- **IndicatorCalculationJob**: 技术指标实时计算
- **RiskControlJob**: 实时风控检查
- **PatternRecognitionJob**: K线形态和模式识别
- **PortfolioTrackingJob**: 投资组合实时跟踪

#### 状态管理策略
```python
# Flink状态管理示例
class TradingStrategyFunction(KeyedProcessFunction):
    def __init__(self):
        self.position_state = None
        self.order_state = None

    def open(self, runtime_context):
        # 初始化状态
        self.position_state = runtime_context.get_state(
            ValueStateDescriptor("position", Types.ROW([...]))
        )
        self.order_state = runtime_context.get_list_state(
            ListStateDescriptor("orders", Types.ROW([...]))
        )
```

### 2. 数据采集服务 (Data Collection Service)
- **Tushare Pro API**: A股基础数据采集
- **Kafka Producer**: 实时数据推送到消息队列
- **数据清洗**: 实时数据质量监控和清洗
- **多层存储**: 热数据→Flink状态, 温数据→Redis, 冷数据→PostgreSQL

### 3. 批处理计算服务 (Batch Processing Service)
- **Spark History Analysis**: 历史数据深度分析
- **Dask Feature Engineering**: 特征工程批量处理
- **Model Training**: 机器学习模型训练
- **Performance Attribution**: 绩效归因分析

### 4. 回测引擎 (Backtesting Engine)
- **事件驱动**: 基于市场事件触发的回测机制
- **Flink集成**: 使用Flink状态管理回测状态
- **多策略支持**: 并行策略回测
- **性能优化**: 向量化计算和缓存优化

## 数据流设计

### 实时数据流 (更新)
```
Tushare API → Kafka → Flink → 实时计算 → Redis → 前端展示
                ↓
            状态存储 → PostgreSQL (历史备份)
```

### 复杂事件处理流
```
行情数据 → Flink CEP → 模式匹配 → 交易信号 → 风控检查 → 订单执行
```

### 批处理数据流
```
历史数据 → Spark/Dask → 特征工程 → 模型训练 → 策略优化 → 回测验证
```

## 性能优化策略 (更新)

### Flink优化
- **并行度调优**: 根据数据量调整并行度
- **状态后端**: RocksDB状态后端，支持大状态
- **Checkpoint策略**: 增量checkpoint，减少开销
- **资源隔离**: 不同作业资源隔离

### Kafka优化
- **分区策略**: 按股票代码分区，保证顺序性
- **压缩配置**: Snappy压缩，平衡性能和压缩比
- **副本策略**: 3副本保证高可用

### 存储优化
- **TimescaleDB**: 时序数据自动分区
- **Redis集群**: 热点数据分布式缓存
- **列式存储**: Parquet格式存储历史数据

## 容错和高可用

### Flink容错
- **Checkpoint**: 分布式一致性快照
- **Savepoint**: 手动触发状态保存
- **作业重启**: 自动故障恢复
- **状态一致性**: Exactly-once处理语义

### 系统高可用
- **服务冗余**: 多实例部署
- **负载均衡**: Nginx/API Gateway负载均衡
- **数据库主从**: PostgreSQL主从复制
- **监控告警**: Prometheus + Grafana监控

## 部署架构

### Flink集群部署
```yaml
# Flink集群配置
apiVersion: flink.apache.org/v1beta1
kind: FlinkDeployment
metadata:
  name: quant-flink-cluster
spec:
  image: flink:1.17-scala_2.12
  flinkVersion: v1_17
  jobManager:
    resource:
      memory: 4g
      cpu: 2
  taskManager:
    resource:
      memory: 8g
      cpu: 4
    replicas: 3
```

### 完整数据管道
```
数据采集 → Kafka → Flink → PostgreSQL/TimescaleDB
    ↓         ↓      ↓         ↓
  监控告警   消息队列 实时计算   历史存储
```

这个架构充分利用了Flink的实时流处理能力，为量化交易提供了毫秒级的数据处理和风控能力，同时通过Kafka实现了数据的可靠传输，通过TimescaleDB实现了时序数据的高效存储。