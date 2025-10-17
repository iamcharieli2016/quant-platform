package com.quantplatform.flink;

import com.quantplatform.flink.functions.*;
import com.quantplatform.flink.models.*;
import com.quantplatform.flink.sinks.*;
import com.quantplatform.flink.sources.*;
import org.apache.flink.api.common.eventtime.WatermarkStrategy;
import org.apache.flink.api.common.functions.AggregateFunction;
import org.apache.flink.api.common.serialization.SimpleStringSchema;
import org.apache.flink.api.common.state.MapStateDescriptor;
import org.apache.flink.api.common.state.ReadOnlyBroadcastState;
import org.apache.flink.api.common.time.Time;
import org.apache.flink.api.common.typeinfo.Types;
import org.apache.flink.api.java.functions.KeySelector;
import org.apache.flink.api.java.tuple.Tuple2;
import org.apache.flink.streaming.api.datastream.*;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.functions.co.BroadcastProcessFunction;
import org.apache.flink.streaming.api.functions.windowing.ProcessWindowFunction;
import org.apache.flink.streaming.api.windowing.assigners.TumblingEventTimeWindows;
import org.apache.flink.streaming.api.windowing.time.Time;
import org.apache.flink.streaming.api.windowing.windows.TimeWindow;
import org.apache.flink.streaming.connectors.kafka.FlinkKafkaConsumer;
import org.apache.flink.streaming.connectors.kafka.FlinkKafkaProducer;
import org.apache.flink.util.Collector;

import java.time.Duration;
import java.util.Properties;

public class StreamingJob {

    public static void main(String[] args) throws Exception {
        // 设置执行环境
        final StreamExecutionEnvironment env = StreamExecutionEnvironment.getExecutionEnvironment();

        // 配置检查点和容错
        env.enableCheckpointing(10000); // 10秒检查点
        env.getCheckpointConfig().setMinPauseBetweenCheckpoints(5000);
        env.getCheckpointConfig().setCheckpointTimeout(60000);
        env.setParallelism(4);

        // Kafka配置
        Properties kafkaProps = new Properties();
        kafkaProps.setProperty("bootstrap.servers", "kafka:9092");
        kafkaProps.setProperty("group.id", "quant-platform-flink");
        kafkaProps.setProperty("auto.offset.reset", "latest");

        // 1. 市场数据流 - 实时行情数据
        FlinkKafkaConsumer<String> marketDataConsumer = new FlinkKafkaConsumer<>(
                "market-data",
                new SimpleStringSchema(),
                kafkaProps
        );

        DataStream<MarketData> marketDataStream = env
                .addSource(marketDataConsumer)
                .name("Market Data Source")
                .map(new MarketDataDeserializer())
                .assignTimestampsAndWatermarks(
                    WatermarkStrategy
                        .<MarketData>forBoundedOutOfOrderness(Duration.ofSeconds(5))
                        .withTimestampAssigner((event, timestamp) -> event.getTimestamp())
                )
                .name("Market Data Stream");

        // 2. 交易信号流 - 策略生成的交易信号
        FlinkKafkaConsumer<String> signalConsumer = new FlinkKafkaConsumer<>(
                "trading-signals",
                new SimpleStringSchema(),
                kafkaProps
        );

        DataStream<TradingSignal> signalStream = env
                .addSource(signalConsumer)
                .name("Trading Signal Source")
                .map(new TradingSignalDeserializer())
                .assignTimestampsAndWatermarks(
                    WatermarkStrategy
                        .<TradingSignal>forBoundedOutOfOrderness(Duration.ofSeconds(1))
                        .withTimestampAssigner((event, timestamp) -> event.getTimestamp())
                )
                .name("Trading Signal Stream");

        // 3. 订单执行流 - 订单状态更新
        FlinkKafkaConsumer<String> orderConsumer = new FlinkKafkaConsumer<>(
                "order-updates",
                new SimpleStringSchema(),
                kafkaProps
        );

        DataStream<OrderUpdate> orderStream = env
                .addSource(orderConsumer)
                .name("Order Update Source")
                .map(new OrderUpdateDeserializer())
                .assignTimestampsAndWatermarks(
                    WatermarkStrategy
                        .<OrderUpdate>forBoundedOutOfOrderness(Duration.ofSeconds(2))
                        .withTimestampAssigner((event, timestamp) -> event.getTimestamp())
                )
                .name("Order Update Stream");

        // 4. 配置广播流 - 动态策略参数
        FlinkKafkaConsumer<String> configConsumer = new FlinkKafkaConsumer<>(
                "strategy-config",
                new SimpleStringSchema(),
                kafkaProps
        );

        DataStream<StrategyConfig> configStream = env
                .addSource(configConsumer)
                .name("Strategy Config Source")
                .map(new StrategyConfigDeserializer())
                .broadcast(STRATEGY_CONFIG_DESCRIPTOR);

        // 实时技术指标计算
        DataStream<TechnicalIndicators> indicatorsStream = marketDataStream
                .keyBy((KeySelector<MarketData, String>) marketData -> marketData.getSymbol())
                .window(TumblingEventTimeWindows.of(Time.minutes(1)))
                .aggregate(new TechnicalIndicatorAggregateFunction())
                .name("Technical Indicators");

        // 交易信号验证与风控
        DataStream<ValidatedSignal> validatedSignals = signalStream
                .connect(configStream)
                .process(new SignalValidationFunction())
                .name("Signal Validation");

        // 订单执行监控
        DataStream<OrderExecutionMetrics> executionMetrics = orderStream
                .keyBy((KeySelector<OrderUpdate, String>) order -> order.getSymbol())
                .window(SlidingEventTimeWindows.of(Time.minutes(5), Time.minutes(1)))
                .aggregate(new OrderMetricsAggregateFunction())
                .name("Order Execution Metrics");

        // 实时风险监控
        DataStream<RiskAlert> riskAlerts = marketDataStream
                .connect(configStream)
                .process(new RiskMonitoringFunction())
                .name("Risk Monitoring");

        // 投资组合实时估值
        DataStream<PortfolioValuation> portfolioValuation = marketDataStream
                .keyBy((KeySelector<MarketData, String>) marketData -> marketData.getSymbol())
                .window(TumblingEventTimeWindows.of(Time.seconds(30)))
                .aggregate(new PortfolioValuationAggregateFunction())
                .name("Portfolio Valuation");

        // 市场微观结构分析
        DataStream<MarketMicrostructure> microstructure = marketDataStream
                .keyBy((KeySelector<MarketData, String>) marketData -> marketData.getSymbol())
                .window(SlidingEventTimeWindows.of(Time.seconds(10), Time.seconds(5)))
                .process(new MarketMicrostructureFunction())
                .name("Market Microstructure");

        // 实时聚合统计
        DataStream<MarketStatistics> marketStats = marketDataStream
                .windowAll(TumblingEventTimeWindows.of(Time.seconds(10)))
                .aggregate(new MarketStatisticsAggregateFunction())
                .name("Market Statistics");

        // 异常检测
        DataStream<AnomalyAlert> anomalies = marketDataStream
                .keyBy((KeySelector<MarketData, String>) marketData -> marketData.getSymbol())
                .process(new AnomalyDetectionFunction())
                .name("Anomaly Detection");

        // 输出到下游系统
        // 1. 发送到Kafka供其他服务消费
        validatedSignals.addSink(new FlinkKafkaProducer<>(
                "validated-signals",
                new ValidatedSignalSerializer(),
                kafkaProps
        )).name("Validated Signals Sink");

        riskAlerts.addSink(new FlinkKafkaProducer<>(
                "risk-alerts",
                new RiskAlertSerializer(),
                kafkaProps
        )).name("Risk Alerts Sink");

        // 2. 写入Redis缓存
        indicatorsStream.addSink(new RedisSink<TechnicalIndicators>(
                "technical-indicators"
        )).name("Redis Technical Indicators");

        marketStats.addSink(new RedisSink<MarketStatistics>(
                "market-statistics"
        )).name("Redis Market Statistics");

        // 3. 写入TimescaleDB
        portfolioValuation.addSink(new TimescaleDBSink<PortfolioValuation>(
                "portfolio_valuations"
        )).name("TimescaleDB Portfolio Valuation");

        executionMetrics.addSink(new TimescaleDBSink<OrderExecutionMetrics>(
                "order_execution_metrics"
        )).name("TimescaleDB Order Metrics");

        // 4. 写入Elasticsearch用于日志和监控
        anomalies.addSink(new ElasticsearchSink<AnomalyAlert>(
                "quant-platform-anomalies"
        )).name("Elasticsearch Anomalies");

        microstructure.addSink(new ElasticsearchSink<MarketMicrostructure>(
                "quant-platform-microstructure"
        )).name("Elasticsearch Microstructure");

        // 5. 发送到WebSocket推送前端
        marketStats.addSink(new WebSocketSink<MarketStatistics>(
                "market-statistics"
        )).name("WebSocket Market Statistics");

        validatedSignals.addSink(new WebSocketSink<ValidatedSignal>(
                "trading-signals"
        )).name("WebSocket Trading Signals");

        // 配置状态描述符
        MapStateDescriptor<String, StrategyConfig> STRATEGY_CONFIG_DESCRIPTOR =
                new MapStateDescriptor<>(
                        "strategy-config",
                        Types.STRING,
                        Types.POJO(StrategyConfig.class)
                );

        // 执行作业
        env.execute("Quant Platform Real-time Stream Processing");
    }

    // 自定义聚合函数示例
    private static class TechnicalIndicatorAggregateFunction
            implements AggregateFunction<MarketData, TechnicalIndicatorAccumulator, TechnicalIndicators> {

        @Override
        public TechnicalIndicatorAccumulator createAccumulator() {
            return new TechnicalIndicatorAccumulator();
        }

        @Override
        public TechnicalIndicatorAccumulator add(MarketData value, TechnicalIndicatorAccumulator accumulator) {
            accumulator.add(value);
            return accumulator;
        }

        @Override
        public TechnicalIndicators getResult(TechnicalIndicatorAccumulator accumulator) {
            return accumulator.getResult();
        }

        @Override
        public TechnicalIndicatorAccumulator merge(TechnicalIndicatorAccumulator a, TechnicalIndicatorAccumulator b) {
            return a.merge(b);
        }
    }

    // 自定义窗口处理函数示例
    private static class MarketMicrostructureFunction
            extends ProcessWindowFunction<MarketData, MarketMicrostructure, String, TimeWindow> {

        @Override
        public void process(String symbol,
                           Context context,
                           Iterable<MarketData> elements,
                           Collector<MarketMicrostructure> out) {

            MarketMicrostructure microstructure = new MarketMicrostructure();
            microstructure.setSymbol(symbol);
            microstructure.setTimestamp(context.window().getEnd());

            // 计算买卖价差、深度、波动率等微观结构指标
            double bidAskSpread = calculateBidAskSpread(elements);
            double marketDepth = calculateMarketDepth(elements);
            double volatility = calculateRealizedVolatility(elements);

            microstructure.setBidAskSpread(bidAskSpread);
            microstructure.setMarketDepth(marketDepth);
            microstructure.setRealizedVolatility(volatility);

            out.collect(microstructure);
        }

        private double calculateBidAskSpread(Iterable<MarketData> elements) {
            // 实现买卖价差计算逻辑
            return 0.0;
        }

        private double calculateMarketDepth(Iterable<MarketData> elements) {
            // 实现市场深度计算逻辑
            return 0.0;
        }

        private double calculateRealizedVolatility(Iterable<MarketData> elements) {
            // 实现已实现波动率计算逻辑
            return 0.0;
        }
    }
}