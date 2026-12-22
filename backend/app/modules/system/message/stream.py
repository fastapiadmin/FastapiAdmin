"""站内消息 SSE 连接管理（向收件人推送轻量未读变化信号）"""

from app.core.sse_manager import SSEConnectionManager

message_stream_manager = SSEConnectionManager(channel="message")
