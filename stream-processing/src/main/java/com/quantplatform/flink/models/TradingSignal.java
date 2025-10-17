package com.quantplatform.flink.models;

import java.math.BigDecimal;
import java.time.Instant;

public class TradingSignal {
    private String signalId;
    private String strategyId;
    private String symbol;
    private SignalType type;
    private SignalAction action;
    private BigDecimal price;
    private BigDecimal quantity;
    private BigDecimal confidence;
    private String reason;
    private long timestamp;
    private String metadata;

    public enum SignalType {
        ENTRY, EXIT, STOP_LOSS, TAKE_PROFIT, REBALANCE
    }

    public enum SignalAction {
        BUY, SELL, HOLD
    }

    public TradingSignal() {}

    public TradingSignal(String signalId, String strategyId, String symbol,
                        SignalType type, SignalAction action, BigDecimal price,
                        BigDecimal quantity, long timestamp) {
        this.signalId = signalId;
        this.strategyId = strategyId;
        this.symbol = symbol;
        this.type = type;
        this.action = action;
        this.price = price;
        this.quantity = quantity;
        this.timestamp = timestamp;
    }

    // Getters and setters
    public String getSignalId() {
        return signalId;
    }

    public void setSignalId(String signalId) {
        this.signalId = signalId;
    }

    public String getStrategyId() {
        return strategyId;
    }

    public void setStrategyId(String strategyId) {
        this.strategyId = strategyId;
    }

    public String getSymbol() {
        return symbol;
    }

    public void setSymbol(String symbol) {
        this.symbol = symbol;
    }

    public SignalType getType() {
        return type;
    }

    public void setType(SignalType type) {
        this.type = type;
    }

    public SignalAction getAction() {
        return action;
    }

    public void setAction(SignalAction action) {
        this.action = action;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public BigDecimal getQuantity() {
        return quantity;
    }

    public void setQuantity(BigDecimal quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getConfidence() {
        return confidence;
    }

    public void setConfidence(BigDecimal confidence) {
        this.confidence = confidence;
    }

    public String getReason() {
        return reason;
    }

    public void setReason(String reason) {
        this.reason = reason;
    }

    public long getTimestamp() {
        return timestamp;
    }

    public void setTimestamp(long timestamp) {
        this.timestamp = timestamp;
    }

    public String getMetadata() {
        return metadata;
    }

    public void setMetadata(String metadata) {
        this.metadata = metadata;
    }

    public boolean isValid() {
        return signalId != null && strategyId != null && symbol != null
                && type != null && action != null && price != null && quantity != null;
    }

    @Override
    public String toString() {
        return "TradingSignal{" +
                "signalId='" + signalId + '\'' +
                ", strategyId='" + strategyId + '\'' +
                ", symbol='" + symbol + '\'' +
                ", type=" + type +
                ", action=" + action +
                ", price=" + price +
                ", quantity=" + quantity +
                ", confidence=" + confidence +
                ", timestamp=" + timestamp +
                '}';
    }
}