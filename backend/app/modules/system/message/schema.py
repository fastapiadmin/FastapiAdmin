from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.base_schema import BaseSchema
from app.core.validator import DateTimeStr


class MessageQueryParam(BaseModel):
    """站内消息查询参数。"""

    is_read: bool | None = Field(default=None, description="是否已读")
    message_type: str | None = Field(default=None, description="消息类型")


class MessageReadSchema(BaseModel):
    """标记消息已读（缺省表示全部未读消息）。"""

    message_ids: list[int] | None = Field(default=None, description="消息ID列表，缺省表示全部")


class MessageUnreadSchema(BaseModel):
    """当前用户未读消息数。"""

    unread: int = Field(default=0, description="未读消息数")


class MessageFeedReadSchema(BaseModel):
    """按来源标记统一消息中心的已读项；都缺省时标记全部。"""

    message_ids: list[int] | None = Field(default=None, description="站内消息ID列表")
    notice_ids: list[int] | None = Field(default=None, description="公告/通知ID列表")


class MessageFeedItemSchema(BaseModel):
    """统一消息中心条目：站内消息 + 已发布的公告/通知。"""

    key: str = Field(description="跨来源唯一键，如 message:1 / notice:2")
    source: Literal["message", "notice"] = Field(description="数据来源")
    id: int = Field(description="来源表主键ID")
    title: str = Field(description="标题")
    content: str | None = Field(default=None, description="内容")
    message_type: str = Field(description="类型：message_type / notice / announcement")
    is_read: bool = Field(default=False, description="是否已读")
    read_time: DateTimeStr | None = Field(default=None, description="已读时间")
    link: str | None = Field(default=None, description="点击查看的跳转地址")
    created_time: DateTimeStr | None = Field(default=None, description="创建时间")


class MessageFeedTypeCountSchema(BaseModel):
    """统一消息中心各类型的总数与未读数。"""

    message_type: str = Field(description="消息类型")
    total: int = Field(default=0, description="该类型全部消息数")
    unread: int = Field(default=0, description="该类型未读消息数")


class MessageOutSchema(BaseSchema):
    """站内消息响应模型。"""

    model_config = ConfigDict(from_attributes=True)

    title: str = Field(description="消息标题")
    content: str | None = Field(default=None, description="消息内容")
    message_type: str = Field(description="消息类型")
    biz_type: str | None = Field(default=None, description="业务类型")
    biz_id: str | None = Field(default=None, description="业务ID")
    link: str | None = Field(default=None, description="点击跳转地址")
    is_read: bool = Field(default=False, description="是否已读")
    read_time: DateTimeStr | None = Field(default=None, description="已读时间")
