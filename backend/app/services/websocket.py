import json
import asyncio
from typing import Dict, Set, Optional, Any
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel
import redis.asyncio as redis
from loguru import logger
from ..config import settings


class WebSocketMessage(BaseModel):
    type: str
    data: Any
    timestamp: Optional[datetime] = None


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self.redis_client: Optional[redis.Redis] = None
        self.pubsub: Optional[redis.client.PubSub] = None
        self._running = False

    async def connect(self, websocket: WebSocket, client_id: str):
        await websocket.accept()
        if client_id not in self.active_connections:
            self.active_connections[client_id] = set()
        self.active_connections[client_id].add(websocket)
        logger.info(f"Client {client_id} connected. Total connections: {len(self.active_connections[client_id])}")

    def disconnect(self, websocket: WebSocket, client_id: str):
        if client_id in self.active_connections:
            self.active_connections[client_id].discard(websocket)
            if not self.active_connections[client_id]:
                del self.active_connections[client_id]
        logger.info(f"Client {client_id} disconnected")

    async def send_personal_message(self, message: dict, websocket: WebSocket):
        try:
            await websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")

    async def broadcast_to_client(self, message: dict, client_id: str):
        if client_id in self.active_connections:
            disconnected_sockets = []
            for connection in self.active_connections[client_id]:
                try:
                    await connection.send_text(json.dumps(message))
                except WebSocketDisconnect:
                    disconnected_sockets.append(connection)
                except Exception as e:
                    logger.error(f"Error broadcasting to client {client_id}: {e}")
                    disconnected_sockets.append(connection)

            # Clean up disconnected sockets
            for socket in disconnected_sockets:
                self.active_connections[client_id].discard(socket)

    async def broadcast_to_all(self, message: dict):
        disconnected_clients = []
        for client_id in list(self.active_connections.keys()):
            await self.broadcast_to_client(message, client_id)
            if not self.active_connections[client_id]:
                disconnected_clients.append(client_id)

        # Clean up empty client groups
        for client_id in disconnected_clients:
            del self.active_connections[client_id]

    async def connect_redis(self):
        """连接到Redis用于发布订阅"""
        try:
            self.redis_client = redis.from_url(settings.REDIS_URL)
            self.pubsub = self.redis_client.pubsub()
            await self.pubsub.subscribe("market_data", "trading_signals", "order_updates")
            logger.info("Connected to Redis for WebSocket pub/sub")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")

    async def start_message_listener(self):
        """启动Redis消息监听器"""
        if not self.pubsub:
            await self.connect_redis()

        self._running = True
        while self._running:
            try:
                message = await self.pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message:
                    channel = message['channel'].decode('utf-8')
                    data = json.loads(message['data'])

                    # 根据消息类型广播给相应的客户端
                    if channel == "market_data":
                        await self.broadcast_market_data(data)
                    elif channel == "trading_signals":
                        await self.broadcast_trading_signals(data)
                    elif channel == "order_updates":
                        await self.broadcast_order_updates(data)

            except Exception as e:
                logger.error(f"Error in message listener: {e}")
                await asyncio.sleep(1)

    async def stop_message_listener(self):
        """停止Redis消息监听器"""
        self._running = False
        if self.pubsub:
            await self.pubsub.close()
        if self.redis_client:
            await self.redis_client.close()

    async def broadcast_market_data(self, data: dict):
        """广播市场数据"""
        message = WebSocketMessage(
            type="market_data",
            data=data,
            timestamp=datetime.now()
        )
        await self.broadcast_to_all(message.dict())

    async def broadcast_trading_signals(self, data: dict):
        """广播交易信号"""
        message = WebSocketMessage(
            type="trading_signal",
            data=data,
            timestamp=datetime.now()
        )
        await self.broadcast_to_all(message.dict())

    async def broadcast_order_updates(self, data: dict):
        """广播订单更新"""
        message = WebSocketMessage(
            type="order_update",
            data=data,
            timestamp=datetime.now()
        )
        await self.broadcast_to_all(message.dict())

    async def broadcast_portfolio_update(self, data: dict):
        """广播投资组合更新"""
        message = WebSocketMessage(
            type="portfolio_update",
            data=data,
            timestamp=datetime.now()
        )
        await self.broadcast_to_all(message.dict())

    async def broadcast_backtest_progress(self, data: dict):
        """广播回测进度"""
        message = WebSocketMessage(
            type="backtest_progress",
            data=data,
            timestamp=datetime.now()
        )
        await self.broadcast_to_all(message.dict())


# 全局连接管理器实例
manager = ConnectionManager()


class WebSocketHandler:
    def __init__(self):
        self.manager = manager

    async def handle_websocket(self, websocket: WebSocket, client_id: str):
        """处理WebSocket连接"""
        await self.manager.connect(websocket, client_id)
        try:
            while True:
                # 接收客户端消息
                data = await websocket.receive_text()
                message = json.loads(data)

                # 处理不同类型的消息
                await self.handle_message(websocket, client_id, message)

        except WebSocketDisconnect:
            self.manager.disconnect(websocket, client_id)
        except Exception as e:
            logger.error(f"WebSocket error for client {client_id}: {e}")
            self.manager.disconnect(websocket, client_id)

    async def handle_message(self, websocket: WebSocket, client_id: str, message: dict):
        """处理接收到的消息"""
        message_type = message.get("type")

        if message_type == "subscribe":
            await self.handle_subscribe(websocket, client_id, message)
        elif message_type == "unsubscribe":
            await self.handle_unsubscribe(websocket, client_id, message)
        elif message_type == "ping":
            await self.handle_ping(websocket, client_id)
        elif message_type == "get_market_data":
            await self.handle_get_market_data(websocket, client_id, message)
        elif message_type == "get_portfolio_data":
            await self.handle_get_portfolio_data(websocket, client_id, message)
        else:
            logger.warning(f"Unknown message type: {message_type}")

    async def handle_subscribe(self, websocket: WebSocket, client_id: str, message: dict):
        """处理订阅请求"""
        channels = message.get("channels", [])
        # 这里可以实现更复杂的订阅逻辑
        response = {
            "type": "subscription_confirmed",
            "channels": channels,
            "timestamp": datetime.now().isoformat()
        }
        await self.manager.send_personal_message(response, websocket)

    async def handle_unsubscribe(self, websocket: WebSocket, client_id: str, message: dict):
        """处理取消订阅请求"""
        channels = message.get("channels", [])
        response = {
            "type": "unsubscription_confirmed",
            "channels": channels,
            "timestamp": datetime.now().isoformat()
        }
        await self.manager.send_personal_message(response, websocket)

    async def handle_ping(self, websocket: WebSocket, client_id: str):
        """处理心跳请求"""
        response = {
            "type": "pong",
            "timestamp": datetime.now().isoformat()
        }
        await self.manager.send_personal_message(response, websocket)

    async def handle_get_market_data(self, websocket: WebSocket, client_id: str, message: dict):
        """处理获取市场数据请求"""
        symbol = message.get("symbol")
        # 这里可以集成市场数据服务
        market_data = {
            "symbol": symbol,
            "price": 100.0,  # 示例数据
            "change": 1.5,
            "change_percent": 1.52
        }
        response = {
            "type": "market_data_snapshot",
            "data": market_data,
            "timestamp": datetime.now().isoformat()
        }
        await self.manager.send_personal_message(response, websocket)

    async def handle_get_portfolio_data(self, websocket: WebSocket, client_id: str, message: dict):
        """处理获取投资组合数据请求"""
        portfolio_id = message.get("portfolio_id")
        # 这里可以集成投资组合服务
        portfolio_data = {
            "portfolio_id": portfolio_id,
            "total_value": 1000000.0,  # 示例数据
            "total_return": 0.052,
            "positions": []
        }
        response = {
            "type": "portfolio_data_snapshot",
            "data": portfolio_data,
            "timestamp": datetime.now().isoformat()
        }
        await self.manager.send_personal_message(response, websocket)


# 启动消息监听器
def start_websocket_listener():
    """启动WebSocket消息监听器"""
    asyncio.create_task(manager.start_message_listener())


# 停止消息监听器
def stop_websocket_listener():
    """停止WebSocket消息监听器"""
    asyncio.create_task(manager.stop_message_listener())


# 导出接口
__all__ = ['manager', 'WebSocketHandler', 'start_websocket_listener', 'stop_websocket_listener']