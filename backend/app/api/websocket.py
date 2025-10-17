from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from typing import Optional
import json
from datetime import datetime

from ..services.websocket import manager, WebSocketHandler
from ..services.auth import get_current_user
from ..models.user import User
from ..config import settings

router = APIRouter()
websocket_handler = WebSocketHandler()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = None
):
    """
    WebSocket连接端点

    - **token**: JWT认证令牌（可选，在查询参数中传递）

    支持的消息类型：
    - subscribe: 订阅特定频道
    - unsubscribe: 取消订阅
    - ping: 心跳检测
    - get_market_data: 获取市场数据
    - get_portfolio_data: 获取投资组合数据
    """
    client_id = f"anonymous_{websocket.client.host}"

    # 如果提供了token，进行认证
    if token:
        try:
            from ..services.auth import verify_token
            payload = verify_token(token)
            user_id = payload.get("sub")
            if user_id:
                client_id = f"user_{user_id}"
        except Exception:
            # Token无效，仍然允许连接但标记为匿名用户
            pass

    await websocket_handler.handle_websocket(websocket, client_id)


@router.websocket("/ws/authenticated")
async def authenticated_websocket_endpoint(
    websocket: WebSocket,
    token: str
):
    """
    需要认证的WebSocket连接端点

    - **token**: JWT认证令牌（必需）
    """
    try:
        # 验证token
        from ..services.auth import verify_token
        payload = verify_token(token)
        user_id = payload.get("sub")

        if not user_id:
            await websocket.close(code=1008, reason="Invalid authentication")
            return

        client_id = f"user_{user_id}"
        await websocket_handler.handle_websocket(websocket, client_id)

    except Exception as e:
        await websocket.close(code=1008, reason="Authentication failed")


@router.websocket("/ws/market-data")
async def market_data_websocket(
    websocket: WebSocket,
    symbols: Optional[str] = None
):
    """
    市场数据WebSocket端点

    - **symbols**: 逗号分隔的股票代码列表（可选）
    """
    client_id = f"market_data_{websocket.client.host}"

    await manager.connect(websocket, client_id)

    try:
        # 处理客户端连接
        symbol_list = []
        if symbols:
            symbol_list = symbols.split(",")

        # 发送初始数据
        if symbol_list:
            for symbol in symbol_list:
                market_data = {
                    "symbol": symbol,
                    "price": 100.0,  # 示例数据
                    "change": 1.5,
                    "change_percent": 1.52,
                    "volume": 1000000,
                    "timestamp": datetime.now().isoformat()
                }

                message = {
                    "type": "market_data_snapshot",
                    "data": market_data,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(message, websocket)

        # 持续接收和处理消息
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            # 处理市场数据相关消息
            if message.get("type") == "subscribe_symbols":
                new_symbols = message.get("symbols", [])
                symbol_list.extend(new_symbols)

                # 发送确认
                confirmation = {
                    "type": "subscription_confirmed",
                    "symbols": symbol_list,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(confirmation, websocket)

            elif message.get("type") == "unsubscribe_symbols":
                symbols_to_remove = message.get("symbols", [])
                symbol_list = [s for s in symbol_list if s not in symbols_to_remove]

                # 发送确认
                confirmation = {
                    "type": "unsubscription_confirmed",
                    "symbols": symbol_list,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(confirmation, websocket)

            elif message.get("type") == "ping":
                pong = {
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(pong, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)
    except Exception as e:
        manager.disconnect(websocket, client_id)


@router.websocket("/ws/portfolio/{portfolio_id}")
async def portfolio_websocket(
    websocket: WebSocket,
    portfolio_id: int,
    token: Optional[str] = None
):
    """
    投资组合实时数据WebSocket端点

    - **portfolio_id**: 投资组合ID
    - **token**: JWT认证令牌（可选）
    """
    client_id = f"portfolio_{portfolio_id}_{websocket.client.host}"

    # 验证用户权限（如果提供了token）
    if token:
        try:
            from ..services.auth import verify_token
            payload = verify_token(token)
            user_id = payload.get("sub")

            # 这里应该检查用户是否有权限访问该投资组合
            # 简化处理，直接允许连接
            client_id = f"user_{user_id}_portfolio_{portfolio_id}"

        except Exception:
            # Token无效，仍然允许连接但标记为匿名用户
            pass

    await manager.connect(websocket, client_id)

    try:
        # 发送投资组合初始数据
        portfolio_data = {
            "portfolio_id": portfolio_id,
            "total_value": 1000000.0,  # 示例数据
            "total_return": 0.052,
            "positions": [
                {
                    "symbol": "000001",
                    "name": "平安银行",
                    "quantity": 1000,
                    "current_price": 12.45,
                    "market_value": 12450.0,
                    "return_percent": 2.3
                }
            ],
            "timestamp": datetime.now().isoformat()
        }

        message = {
            "type": "portfolio_snapshot",
            "data": portfolio_data,
            "timestamp": datetime.now().isoformat()
        }
        await manager.send_personal_message(message, websocket)

        # 持续接收和处理消息
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            # 处理投资组合相关消息
            if message.get("type") == "refresh":
                # 重新发送最新数据
                updated_data = {
                    "portfolio_id": portfolio_id,
                    "total_value": 1000050.0,  # 更新后的数据
                    "total_return": 0.053,
                    "timestamp": datetime.now().isoformat()
                }

                response = {
                    "type": "portfolio_updated",
                    "data": updated_data,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(response, websocket)

            elif message.get("type") == "ping":
                pong = {
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(pong, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)
    except Exception as e:
        manager.disconnect(websocket, client_id)


@router.websocket("/ws/trading-signals")
async def trading_signals_websocket(
    websocket: WebSocket,
    strategy_id: Optional[str] = None
):
    """
    交易信号WebSocket端点

    - **strategy_id**: 策略ID（可选，用于过滤特定策略的信号）
    """
    client_id = f"trading_signals_{websocket.client.host}"

    await manager.connect(websocket, client_id)

    try:
        # 发送初始信号（如果有）
        if strategy_id:
            # 这里可以获取该策略的最近信号
            signals = [
                {
                    "signal_id": "sig_001",
                    "strategy_id": strategy_id,
                    "symbol": "000001",
                    "action": "BUY",
                    "price": 12.45,
                    "confidence": 0.85,
                    "timestamp": datetime.now().isoformat()
                }
            ]

            message = {
                "type": "trading_signals_snapshot",
                "data": signals,
                "timestamp": datetime.now().isoformat()
            }
            await manager.send_personal_message(message, websocket)

        # 持续接收和处理消息
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            # 处理交易信号相关消息
            if message.get("type") == "filter_strategy":
                strategy_id = message.get("strategy_id")
                # 更新过滤条件
                confirmation = {
                    "type": "filter_updated",
                    "strategy_id": strategy_id,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(confirmation, websocket)

            elif message.get("type") == "ping":
                pong = {
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(pong, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)
    except Exception as e:
        manager.disconnect(websocket, client_id)


@router.websocket("/ws/backtest/{backtest_id}")
async def backtest_progress_websocket(
    websocket: WebSocket,
    backtest_id: int
):
    """
    回测进度WebSocket端点

    - **backtest_id**: 回测ID
    """
    client_id = f"backtest_{backtest_id}_{websocket.client.host}"

    await manager.connect(websocket, client_id)

    try:
        # 发送当前进度
        progress_data = {
            "backtest_id": backtest_id,
            "progress": 25,  # 示例进度
            "status": "running",
            "current_date": "2024-01-15",
            "estimated_completion": "2024-01-15T15:30:00Z",
            "timestamp": datetime.now().isoformat()
        }

        message = {
            "type": "backtest_progress",
            "data": progress_data,
            "timestamp": datetime.now().isoformat()
        }
        await manager.send_personal_message(message, websocket)

        # 持续接收和处理消息
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            # 处理回测相关消息
            if message.get("type") == "cancel":
                # 这里可以集成取消回测的逻辑
                confirmation = {
                    "type": "cancellation_requested",
                    "backtest_id": backtest_id,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(confirmation, websocket)

            elif message.get("type") == "ping":
                pong = {
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(pong, websocket)

    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)
    except Exception as e:
        manager.disconnect(websocket, client_id)


# 辅助函数用于从其他服务发送WebSocket消息
async def broadcast_market_data(data: dict):
    """广播市场数据更新"""
    await manager.broadcast_market_data(data)


async def broadcast_trading_signal(data: dict):
    """广播交易信号"""
    await manager.broadcast_trading_signals(data)


async def broadcast_order_update(data: dict):
    """广播订单更新"""
    await manager.broadcast_order_updates(data)


async def broadcast_portfolio_update(data: dict):
    """广播投资组合更新"""
    await manager.broadcast_portfolio_update(data)


async def broadcast_backtest_progress(data: dict):
    """广播回测进度"""
    await manager.broadcast_backtest_progress(data)


# 在应用启动时启动WebSocket监听器
from ..main import app

@app.on_event("startup")
async def startup_websocket():
    """启动WebSocket服务"""
    await manager.connect_redis()
    start_websocket_listener()

@app.on_event("shutdown")
async def shutdown_websocket():
    """关闭WebSocket服务"""
    stop_websocket_listener()
    await manager.stop_message_listener()