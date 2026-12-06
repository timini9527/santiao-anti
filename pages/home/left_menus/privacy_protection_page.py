from core.logger_utils import logger, LogIcon
from locators.home.left_menus.privacy_protection_locator import PrivacyProtectionLocator
from pages.common.common_page import CommonPage


class PrivacyProtectionPage(CommonPage):
    """
    隐私防护详情页面对象 (三端统一 Page Object)
    入口路径：首页侧边栏 -> 设置中心 (SettingsCenterPage) -> 隐私防护
    主要功能：
      1. 顶部导航：等待页面加载、返回、获取页面标题
      2. 4 大开关控制 (获取开关状态、按目标态切换)：
         - 允许手机号码搜索
         - 允许三条ID搜索
         - 群邀请确认
         - 断网屏保
      3. 4 大核心安全条目跳转：
         - 聊天密码、锁屏密码、黑名单、青少年模式
    """

    # =========================================================================
    # 1. 顶部导航与页面加载
    # =========================================================================
    def wait_for_page_load(self, timeout: float = 5.0) -> bool:
        """等待隐私防护页面加载完成（校验顶部标题为“隐私防护”）。"""
        logger.info(f"{LogIcon.WAIT} 等待【隐私防护】页面加载完成...")
        title = self.get_attribute(
            PrivacyProtectionLocator.TOP_TV_TITLE,
            "text",
            timeout=timeout,
            raise_exception=False,
        )
        loaded = title == "隐私防护"
        logger.info(f"{LogIcon.SUCCESS if loaded else LogIcon.WARN} 【隐私防护】页面加载{'成功' if loaded else f'未命中(标题={title!r})'}")
        return loaded

    def click_back(self) -> None:
        """点击左上角返回按钮"""
        logger.info(f"{LogIcon.SETUP} 点击左上角返回按钮")
        self.click(PrivacyProtectionLocator.TOP_IV_BACK_BTN)

    def get_page_title(self) -> str:
        """获取页面顶部标题文本"""
        logger.info(f"{LogIcon.FIND} 正在获取页面标题...")
        title = self.get_attribute(PrivacyProtectionLocator.TOP_TV_TITLE, "text")
        logger.info(f"{LogIcon.SETUP} 页面标题: {title}")
        return title

    # =========================================================================
    # 2. 开关控件
    # =========================================================================
    def _get_switch_status(self, locator: object, label: str) -> str:
        """统一读取指定隐私防护开关的 checked 状态。"""
        logger.info(f"{LogIcon.FIND} 正在获取【{label}】开关状态...")
        status = self.get_attribute(locator, "checked")
        logger.info(f"{LogIcon.SETUP} 【{label}】开关状态: {status}")
        return status

    def _set_switch_state(self, locator: object, label: str, enable: str = "true") -> None:
        """按预期开关状态幂等切换指定隐私防护开关。"""
        logger.info(f"{LogIcon.SETUP} 点击切换【{label}】开关 (目标: {enable})")
        if str(self._get_switch_status(locator, label)).lower() == str(enable).lower():
            logger.info(f"{LogIcon.ACTION} 【{label}】开关状态已是预期状态，无需操作")
            return
        logger.info(f"{LogIcon.ACTION} 【{label}】开关状态与预期状态不符，正在点击切换")
        self.click(locator)

    # --- 允许手机号码搜索 ---
    def get_switch_phone_search_status(self) -> str:
        """获取【允许手机号码搜索】开关状态"""
        return self._get_switch_status(PrivacyProtectionLocator.SWITCH_PHONE_SEARCH, "允许手机号码搜索")

    def click_switch_phone_search(self, enable: str = "true") -> None:
        """点击切换【允许手机号码搜索】开关"""
        self._set_switch_state(PrivacyProtectionLocator.SWITCH_PHONE_SEARCH, "允许手机号码搜索", enable=enable)

    # --- 允许三条ID搜索 ---
    def get_switch_stid_search_status(self) -> str:
        """获取【允许三条ID搜索】开关状态"""
        return self._get_switch_status(PrivacyProtectionLocator.SWITCH_STID_SEARCH, "允许三条ID搜索")

    def click_switch_stid_search(self, enable: str = "true") -> None:
        """点击切换【允许三条ID搜索】开关"""
        self._set_switch_state(PrivacyProtectionLocator.SWITCH_STID_SEARCH, "允许三条ID搜索", enable=enable)

    # --- 群邀请确认 ---
    def get_switch_group_invite_confirm_status(self) -> str:
        """获取【群邀请确认】开关状态"""
        return self._get_switch_status(PrivacyProtectionLocator.SWITCH_GROUP_INVITE_CONFIRM, "群邀请确认")

    def click_switch_group_invite_confirm(self, enable: str = "true") -> None:
        """点击切换【群邀请确认】开关"""
        self._set_switch_state(PrivacyProtectionLocator.SWITCH_GROUP_INVITE_CONFIRM, "群邀请确认", enable=enable)

    # --- 断网屏保 ---
    def get_switch_offline_screensaver_status(self) -> str:
        """获取【断网屏保】开关状态"""
        return self._get_switch_status(PrivacyProtectionLocator.SWITCH_OFFLINE_SCREENSAVER, "断网屏保")

    def click_switch_offline_screensaver(self, enable: str = "true") -> None:
        """点击切换【断网屏保】开关"""
        self._set_switch_state(PrivacyProtectionLocator.SWITCH_OFFLINE_SCREENSAVER, "断网屏保", enable=enable)

    # =========================================================================
    # 3. 核心功能条目跳转
    # =========================================================================
    def click_chat_password(self) -> None:
        """点击进入【聊天密码】设置页面"""
        logger.info(f"{LogIcon.SETUP} 点击进入【聊天密码】")
        self.click(PrivacyProtectionLocator.ITEM_CHAT_PWD)

    def click_lock_password(self) -> None:
        """点击进入【锁屏密码】设置页面"""
        logger.info(f"{LogIcon.SETUP} 点击进入【锁屏密码】")
        self.click(PrivacyProtectionLocator.ITEM_LOCK_PWD)

    def click_blacklist(self) -> None:
        """点击进入【黑名单】列表页面"""
        logger.info(f"{LogIcon.SETUP} 点击进入【黑名单】")
        self.click(PrivacyProtectionLocator.ITEM_BLACKLIST)

    def click_teen_mode(self) -> None:
        """点击进入【青少年模式】设置页面"""
        logger.info(f"{LogIcon.SETUP} 点击进入【青少年模式】")
        self.click(PrivacyProtectionLocator.ITEM_TEEN_MODE)

    # =========================================================================
    # 4. 设置聊天密码页面（校验登录密码 + 设定 6 位数字聊天密码）
    # =========================================================================
    def wait_for_chat_pwd_set_page_load(self, timeout: float = 5.0) -> bool:
        """等待【设置聊天密码】页面加载完成（校验主标题“验证您的登录密码”可见）。"""
        logger.info(f"{LogIcon.WAIT} 等待【设置聊天密码】页面加载完成...")
        loaded = self.is_element_exist(
            PrivacyProtectionLocator.CHAT_PWD_VERIFY_TITLE,
            timeout=timeout,
            raise_exception=False,
            expect_missing=True,
        )
        logger.info(
            f"{LogIcon.SUCCESS if loaded else LogIcon.WARN} "
            f"【设置聊天密码】页面加载{'成功' if loaded else '超时'}"
        )
        return loaded

    def set_chat_password(self, login_password: str, chat_password: str) -> None:
        """
        在【聊天密码】设置页面依次输入登录密码与两次 6 位数字聊天密码并点击【确定】提交。
        :param login_password: 当前账号三条登录密码
        :param chat_password: 拟设置的 6 位数字聊天密码
        """
        if len(chat_password) != 6 or not chat_password.isdigit():
            raise ValueError(f"❌ 聊天密码必须为 6 位数字，当前传入: '{chat_password}'")
        logger.info(f"{LogIcon.ACTION} 准备在【设置聊天密码】页完成密码初始化...")
        self.send_keys(PrivacyProtectionLocator.CHAT_PWD_LOGIN_INPUT, login_password, clear=False)
        self.send_keys(PrivacyProtectionLocator.CHAT_PWD_NEW_INPUT, chat_password, clear=False)
        self.send_keys(PrivacyProtectionLocator.CHAT_PWD_CONFIRM_INPUT, chat_password, clear=False)
        # TODO：收起键盘方案三端不一致待定：
        # self.hide_keyboard_robust()

        self.click(PrivacyProtectionLocator.CHAT_PWD_SUBMIT_BTN)
        logger.info(f"{LogIcon.SUCCESS} 已提交【设置聊天密码】表单")
