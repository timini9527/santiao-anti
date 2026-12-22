from enum import StrEnum


class CmdMsg(StrEnum):
    """
    聊天消息流内的系统通知（CMD 居中提示）文本枚举
    继承自 StrEnum，具备字符串原生特性（无需调用 .value 即可当 str 使用），用于统一管理聊天流系统消息断言文案。
    """

    # --------------------------------------------------------------------------
    # 1. 通用 / 单聊系统通知
    # --------------------------------------------------------------------------
    RECALL_MESSAGE = "撤回了一条消息"
    PAT = "拍了拍"
    SCREENSHOT = "截屏"

    # --------------------------------------------------------------------------
    # 2. 群成员与角色变更
    # --------------------------------------------------------------------------
    GROUP_INVITE_JOIN = "邀请你加入群聊"
    GROUP_JOIN = "加入群聊"
    GROUP_REMOVE_MEMBER = "移出群聊"
    GROUP_RENAME = "修改群名称"
    GROUP_ADMIN = "管理员"
    GROUP_OWNER = "群主"

    # --------------------------------------------------------------------------
    # 3. 群管理与权限开关
    # --------------------------------------------------------------------------
    GROUP_INVITE_CONFIRM_ON = '已启用"群聊邀请确认"'
    GROUP_INVITE_CONFIRM_OFF = "已恢复默认进群模式"
    GROUP_MUTE_ALL_ON = "开启全员禁言"
    GROUP_MUTE_ALL_OFF = "关闭全员禁言"
    GROUP_FORBID_ADD_FRIEND_ON = "开启群禁止加好友"
    GROUP_FORBID_ADD_FRIEND_OFF = "关闭群禁止加好友"

    def for_platform(self, platform: str | None = None) -> str:
        """
        按运行平台返回对应系统通知文案；未配置平台特例时回退默认文案。
        :param platform: 运行平台名称（如 'android' / 'harmonyos' / 'ios'）
        :return: 适配目标平台的预期 CMD 系统通知文本
        """
        platform_key = (platform or "").strip().lower()
        return _PLATFORM_CMD_OVERRIDES.get((self, platform_key), str(self))


# 仅登记与默认文案不一致的平台特例，避免枚举名出现 _HOS / _IOS 后缀膨胀
_PLATFORM_CMD_OVERRIDES: dict[tuple[CmdMsg, str], str] = {
    (CmdMsg.GROUP_MUTE_ALL_ON, "ios"): "开启群禁言",
    (CmdMsg.GROUP_MUTE_ALL_OFF, "ios"): "关闭群禁言",
}
