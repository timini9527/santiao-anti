import time
from typing import Literal
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from pages.common.common_page import CommonPage
from pages.friend.profile.chat_contact_card_page import ChatContactCardPage
from locators.friend.profile.contact_detail_locator import ContactDetailLocator
from utils.cv_recognition.ocr_utils import OcrUtils
from core.logger_utils import logger, LogIcon


class ContactDetailPage(CommonPage):
    """好友资料详情页面对象"""

    # 资料页 - 等待加载资料详情页
    def wait_for_detail_page_load(self, timeout: int = 10, raise_exception: bool = True) -> bool:
        """ 资料页 - 等待加载资料详情页 """
        logger.info(f"{LogIcon.WAIT} 资料详情页 - 等待加载 (超时: {timeout}s)")
        is_exist = self.is_element_exist(ContactDetailLocator.TV_NAME, timeout=timeout, raise_exception=raise_exception)
        if is_exist:
            logger.info(f"{LogIcon.SUCCESS} 资料详情页加载完成")
            return True
        logger.warning(f"{LogIcon.WARN} 资料详情页未成功加载")
        return False
    
    # 资料页 - 等待资料卡加载成功
    def wait_for_profile_card_load(self, timeout: int = 10, raise_exception: bool = True) -> bool:
        """ 资料页 - 等待资料卡加载成功 """
        logger.info(f"{LogIcon.WAIT} 资料卡 - 等待加载 (超时: {timeout}s)")
        is_exist = self.is_element_exist(ContactDetailLocator.ADD_FRIEND_TV_PROFILE_CARD_TITLE, timeout=timeout, raise_exception=raise_exception)
        if is_exist:
            logger.info(f"{LogIcon.SUCCESS} 资料详情页加载成功")
            return True
        logger.warning(f"{LogIcon.WARN} 资料详情页未成功加载")
        return False

    # 资料页 - 点击更多图标
    def click_iv_right(self) -> None:
        """ 资料页 - 点击更多图标 """
        logger.info(f"{LogIcon.SETUP} 资料详情页 - 点击更多图标")
        self.click(ContactDetailLocator.IV_RIGHT)

    # 资料页 - 点击返回按钮
    def click_iv_back(self) -> None:
        """ 资料页 - 点击返回按钮 """
        logger.info(f"{LogIcon.SETUP} 资料详情页 - 点击返回按钮")
        self.click(ContactDetailLocator.TOP_IV_BACK_BTN)

    # 资料页 - 获取资料页原始昵称
    def get_raw_nickname(self) -> str:
        """ 资料页 - 获取资料页原始昵称 """
        raw_nickname = self.get_attribute(ContactDetailLocator.TV_NAME_XPATH, "text")
        raw_nickname = self.clean_ui_text(raw_nickname)
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 资料详情页 - 获取原始昵称: {raw_nickname}")
        return raw_nickname

    # 资料页 - 获取资料页显示的昵称
    def get_contact_nickname(self, raise_exception: bool = True) -> str:
        """ 资料页 - 获取资料页显示的昵称 """
        nickname = self.get_attribute(ContactDetailLocator.INFO_NICKNAME, "text", raise_exception=raise_exception)
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 资料详情页 - 获取昵称: {nickname}")
        return nickname
    
    # 资料页 - 获取资料页显示的 St ID
    def get_st_id(self) -> str:
        """ 资料页 - 获取资料页显示的 St ID """
        stId = self.get_attribute(ContactDetailLocator.ST_ID, "text")
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 资料详情页 - 获取 St ID: {stId}")
        return stId

    # 资料页 - 获取资料页显示的所在地
    def get_location(self) -> str:
        """ 获取资料页显示的所在地 """
        location = self.get_attribute(ContactDetailLocator.LOCATION, "text")
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 资料详情页 - 获取所在地: {location}")
        return location

    # 资料页 - 点击设置备注
    def click_remark(self) -> None:
        """ 资料页 - 点击 [设置备注] 选项 """
        logger.info(f"{LogIcon.SETUP} 资料详情页 - 点击 [设置备注]")
        self.click(ContactDetailLocator.SET_REMARK_ITEM)

    # 资料页 - 点击推荐给朋友
    def click_recommend(self) -> None:
        """ 资料页 - 点击 [推荐给朋友] 选项 """
        logger.info(f"{LogIcon.SETUP} 资料详情页 - 点击 [推荐给朋友]")
        self.click(ContactDetailLocator.RECOMMEND_ITEM)

    # 资料页 - 点击动态
    def click_moments(self) -> None:
        """ 资料页 - 点击 [动态] 选项 """
        logger.info(f"{LogIcon.SETUP} 资料详情页 - 点击 [动态]")
        self.click(ContactDetailLocator.MOMENTS_ITEM)

    # 资料页 - 点击更多设置
    def click_more_settings(self) -> None:
        """ 资料页 - 点击 [更多] 选项 """
        logger.info(f"{LogIcon.SETUP} 资料详情页 - 点击 [更多] 设置")
        self.click(ContactDetailLocator.MORE_ITEM)
    
    # 资料页 - 点击发送消息
    def click_send_message(self) -> None:
        """ 资料页 - 点击 [发送消息] 按钮，通常会跳转回聊天页 """
        logger.info(f"{LogIcon.ACTION} 资料详情页 - 点击 [发送消息]")
        self.click(ContactDetailLocator.SEND_MSG_BTN)

    # 资料页 - 判断是否显示发送消息按钮
    def has_send_message_button(self, timeout: int = 2) -> bool:
        """ 资料页 - 判断是否显示 [发送消息] 按钮 """
        visible = self.is_element_exist(ContactDetailLocator.SEND_MSG_BTN, timeout=timeout, raise_exception=False)
        if visible:
            logger.info(f"{LogIcon.SUCCESS} 资料详情页 - [发送消息] 按钮存在")
        else:
            logger.warning(f"{LogIcon.WARN} 资料详情页 - [发送消息] 按钮不存在")
        return visible

    # 资料页 - 点击音视频通话
    def click_voice_video_call(self) -> None:
        """ 资料页 - 点击 [音视频通话] 按钮 """
        logger.info(f"{LogIcon.ACTION} 资料详情页 - 点击 [音视频通话]")
        self.click(ContactDetailLocator.CALL_BTN)

    # 非好友 - 点击申请加好友
    def click_add_friend(self) -> None:
        """ 非好友 - 点击 [申请加好友] 按钮 """
        logger.info(f"{LogIcon.ACTION} 资料详情页 - 点击 [申请加好友]")
        self.click(ContactDetailLocator.WHITE_UNFRIEND)

    # 非好友 - 验证当前页面是否存在申请按钮
    def has_add_friend_button(self) -> bool:
        """ 非好友 - 验证当前页面是否存在申请按钮 """
        res = self.is_element_exist(ContactDetailLocator.WHITE_UNFRIEND, timeout=1)
        if res:
            logger.info(f"{LogIcon.SUCCESS} 资料详情页 - 申请加好友按钮存在")
        else:
            logger.warning(f"{LogIcon.WARN} 资料详情页 - 申请加好友按钮不存在")
        return res

    # ======================================================================
    # 逻辑相关
    # ======================================================================
    # 资料详情页 - 验证当前是否在资料详情页
    def verify_is_on_detail_page(self, card_info: dict, msgType: Literal['friend', 'group'] = 'friend') -> bool:
        """验证当前是否在资料详情页（好友模式兼容已设备注名：主标题 tv_name 或昵称行 tv_small_name 任一命中即可）。"""
        self.wait_for_detail_page_load()

        if msgType == 'friend':
            expected_name = str(card_info.get('name', '')).strip()
            expected_st_id = str(card_info.get('stId', '')).strip()
            display_name = self.get_raw_nickname()
            small_nickname = ""
            name_matched = bool(expected_name) and expected_name in display_name
            if not name_matched:
                raw_small = self.get_attribute(
                    ContactDetailLocator.INFO_NICKNAME,
                    "text",
                    timeout=1,
                    raise_exception=False,
                    expect_missing=True,
                )
                small_nickname = self.clean_ui_text(raw_small)
                name_matched = bool(expected_name) and expected_name in small_nickname

            stId = self.get_st_id()
            st_id_matched = (not expected_st_id) or (expected_st_id in stId)
            if name_matched and st_id_matched:
                logger.info(
                    f"{LogIcon.SUCCESS} 资料详情页(好友) - 页面信息匹配成功 "
                    f"(主标题={display_name!r}, 昵称行={small_nickname!r}, stId={stId!r})"
                )
                return True
            logger.error(
                f"{LogIcon.FAIL} 资料详情页(好友) - 页面信息匹配失败，"
                f"预期: name={expected_name!r}, stId={expected_st_id!r}；"
                f"实际: 主标题={display_name!r}, 昵称行={small_nickname!r}, stId={stId!r}"
            )
            return False
        elif msgType == 'group':
            group_name = ChatContactCardPage(self.driver).get_group_name()
            if card_info['name'] in group_name:
                logger.info(f"{LogIcon.SUCCESS} 资料详情页(群聊) - 页面信息匹配成功")
                return True
            else:
                logger.error(f"{LogIcon.FAIL} 资料详情页(群聊) - 页面信息匹配失败，预期名称: {card_info['name']}, 实际: {group_name}")
                return False
        return False

    # =================================================================================
    # 他人/非好友资料卡相关业务方法
    # =================================================================================
    # 添加好友详情 - 获取添加好友详情页的昵称
    def get_add_friend_name(self) -> str:
        """ 获取添加好友详情页的昵称 """
        name = self.get_attribute(ContactDetailLocator.ADD_FRIEND_TV_NAME_XPATH, "text")
        if name:
            logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 获取添加好友页面昵称: {name}")
        else:
            logger.error(f"{LogIcon.FAIL} 未找到添加好友页面昵称")
        return name

    # 添加好友详情 - 获取添加好友详情页的所在地
    def get_add_friend_location(self) -> str:
        """ 添加好友详情 - 获取添加好友详情页的所在地 """
        location = self.get_attribute(ContactDetailLocator.ADD_FRIEND_TV_LOCATION, "text")
        if location:
            logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 获取添加好友页面所在地: {location}")
        else:
            logger.error(f"{LogIcon.FAIL} 未找到添加好友页面所在地")
        return location

    # 添加好友详情 - 点击好友动态
    def click_add_friend_moments(self) -> None:
        """ 添加好友详情 - 点击好友动态 """
        logger.info(f"{LogIcon.SETUP} 点击添加好友详情页的好友动态")
        self.click(ContactDetailLocator.ADD_FRIEND_TITLE_MOMENTS)

    # 添加好友详情 - 获取资料卡标题
    def get_add_friend_profile_card_title(self) -> str:
        """ 添加好友详情 - 获取资料卡标题 """
        title = self.get_attribute(ContactDetailLocator.ADD_FRIEND_TV_PROFILE_CARD_TITLE, "text")
        if title:
            logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 获取添加好友页面资料卡标题: {title}")
        else:
            logger.error(f"{LogIcon.FAIL} 未找到添加好友页面资料卡标题")
        return title

    # 添加好友详情 - 获取资料卡描述
    def get_add_friend_profile_card_desc(self) -> str:
        """ 添加好友详情 - 获取资料卡描述 """
        desc = self.get_attribute(ContactDetailLocator.ADD_FRIEND_TV_PROFILE_CARD_DESC, "text")
        if desc:
            logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 获取添加好友页面资料卡描述: {desc}")
        else:
            logger.error(f"{LogIcon.FAIL} 未找到添加好友页面资料卡描述")
        return desc

    # 添加好友详情 - 检查是否显示为未添加好友
    def is_add_friend_unfriend_visible(self, timeout: int = 2, raise_exception: bool = False) -> bool:
        """ 添加好友详情 - 检查是否显示为未添加好友 / [添加好友] 申请按钮 """
        res = self.is_element_exist(ContactDetailLocator.ADD_FRIEND_TV_ADD_FRIEND_XPATH, timeout=timeout, raise_exception=raise_exception)
        if res:
            logger.info(f"{LogIcon.ACTION} 🧐 [Action - ContactDetail] 添加好友页面 - 显示为未添加好友")
        else:
            logger.warning(f"{LogIcon.WARN} 添加好友页面 - 未显示未添加好友")
        return res

    # 添加好友详情 - 点击添加好友按钮
    def click_add_friend_button(self) -> None:
        """ 添加好友详情 - 点击添加好友按钮 """
        logger.info(f"{LogIcon.SETUP} 添加好友详情页 - 准备点击添加好友按钮")
        if not self.is_add_friend_unfriend_visible():
            logger.error(f"{LogIcon.FAIL} 添加好友页面 - 未显示未添加好友")
            return
        logger.info(f"{LogIcon.SETUP} 添加好友详情页 - 执行点击添加好友按钮")
        self.click(ContactDetailLocator.ADD_FRIEND_TV_ADD_FRIEND_XPATH)

    # ==============================================================
    # 好友详情页面
    # ==============================================================
        
    # 好友详情页面 - 点击解除好友关系
    def click_unfriend_tv_unfriend(self) -> None:
        """ 好友详情页面 - 点击解除好友关系 """
        logger.info(f"{LogIcon.SETUP} 好友详情页 - 点击解除好友关系")
        self.click(ContactDetailLocator.UNFRIEND_TV_UNFRIEND)

    # 好友资料 - 确认操作
    def confirm_two_btn_comment(self) -> None:
        """ 好友资料 - 确认操作 """
        logger.info(f"{LogIcon.SETUP} 好友资料 - 点击确认操作按钮")
        self.click(ContactDetailLocator.DIALOG_CONFIRM_BTN)
    
    # 好友资料 - 取消操作
    def cancel_two_btn_comment(self) -> None:
        """ 好友资料 - 取消操作 """
        logger.info(f"{LogIcon.SETUP} 好友资料 - 尝试执行取消操作")
        cancel_btn = self.find_element(
            ContactDetailLocator.DIALOG_CANCEL_BTN,
            timeout=1,
            raise_exception=False,
            expect_missing=True,
        )
        if cancel_btn is not None:
            logger.info(f"{LogIcon.SETUP} 好友资料 - 点击取消操作按钮")
            self.click_element(cancel_btn, desc="好友资料取消操作按钮")
        else:
            logger.info(f"{LogIcon.SETUP} 好友资料 - 无需取消操作")

    # 好友资料 - 点击右上角更多并删除好友
    def delete_contact(self) -> bool:
        """ 好友资料 - 在好友详情页中，点击更多并删除好友 """
        logger.info(f"{LogIcon.SETUP} 好友资料 - 准备删除好友")
        try:
            self.click_iv_right()
            self.click_unfriend_tv_unfriend()
            self.confirm_two_btn_comment()
            logger.info(f"{LogIcon.SETUP} 好友资料 - 点击右上角更多并删除好友成功")
            return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 好友资料 - 点击右上角更多并删除好友失败: {e}")
            return False

    # 好友资料 - 获取好友昵称并格式化
    def get_formatted_friend_name(self) -> str:
        """ 好友资料 - 获取好友详情页的显示名称并格式化 """
        raw_name = self.get_raw_nickname()
        if not raw_name:
            logger.error(f"{LogIcon.FAIL} 未获取到好友昵称")
            return ""
        formatted_name = self.clean_ui_text(raw_name)
        if not formatted_name:
            logger.error(f"{LogIcon.FAIL} 格式化后的好友昵称为空")
            return ""
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 获取到格式化后的好友昵称: {formatted_name}")
        return formatted_name
        
    # 好友资料 - 点击好友资料标题行
    def click_friend_detail_title_remark(self) -> None:
        """ 好友资料 - 点击好友资料标题行 """
        logger.info(f"{LogIcon.SETUP} 好友资料 - 点击好友资料标题行")
        self.click(ContactDetailLocator.ADD_FRIEND_TITLE_REMARK)

    # 好友资料 - 设置好友备注名
    def set_contact_remark(self, remark_name: str) -> bool:
        """
        在好友详情页中，设置好友备注名
        Returns:
            bool: 是否操作成功
        """
        logger.info(f"{LogIcon.SETUP} 准备设置备注为: {remark_name}")
        try:
            # 1. 点击设置备注项
            self.click_remark()
            time.sleep(1)

            # 2. 定位备注名输入框输入内容（定位器已收口至 ContactDetailLocator）
            logger.info(f"{LogIcon.SETUP} 输入新备注名: {remark_name}")
            self.send_keys(ContactDetailLocator.REMARK_INPUT_FALLBACK, remark_name)

            # 3. 点击完成/保存按钮
            logger.info(f"{LogIcon.SETUP} 点击保存备注按钮")
            self.click(ContactDetailLocator.REMARK_SAVE_BTN)
            logger.info(f"{LogIcon.SUCCESS} 设置好友备注成功")
            time.sleep(1)
            return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 设置好友备注失败: {e}")
            return False

    # ==============================================================
    # 资料卡电话与呼叫弹窗功能
    # ==============================================================
    # 好友详情 - 点击 全部 获取号码
    def click_all_phone_numbers(self) -> bool:
        """ 好友详情 - 点击 全部 获取号码 """
        logger.info(f"{LogIcon.SETUP} 好友详情页 - 准备点击 [全部] 识别号码")
        result = OcrUtils(self.driver, base_page=self).click_text_by_ocr("全部", exact_match=False)
        if result:
            logger.info(f"{LogIcon.SETUP} 好友详情页 - 点击 全部 获取号码成功")
        else:
            logger.error(f"{LogIcon.FAIL} 好友详情页 - 点击 全部 获取号码失败")
        return result
    
    # 好友详情 - 等待电话资料卡加载出来
    def wait_for_phone_sheet_load(self, timeout: int = 10) -> bool:
        """ 好友详情 - 等待电话资料卡加载出来 """
        logger.info(f"{LogIcon.WAIT} 好友详情页 - 等待电话资料卡加载 (超时: {timeout}s)")
        result = self.is_element_exist(ContactDetailLocator.DESIGN_BOTTOM_SHEET, timeout=timeout)
        if result:
            logger.info(f"{LogIcon.SETUP} 好友详情页 - 等待电话资料卡加载成功")
        else:
            logger.error(f"{LogIcon.FAIL} 好友详情页 - 等待电话资料卡加载失败")
        return result

    # 好友详情 - 点击资料卡电话行
    def click_row_profile_phone(self) -> None:
        """ 好友详情 - 点击资料卡电话行 """
        logger.info(f"{LogIcon.SETUP} 好友详情页 - 点击资料卡电话行")
        self.click(ContactDetailLocator.ROW_PROFILE_PHONE)
    
    # 好友详情 - 资料卡电话行是否存在
    def is_row_profile_phone(self) -> bool:
        """ 好友详情 - 资料卡电话行是否存在 """
        is_exist = self.is_element_exist(ContactDetailLocator.ROW_PROFILE_PHONE, timeout=1)
        if is_exist:
            logger.info(f"{LogIcon.SETUP} 好友详情页 - 资料卡电话行存在")
        else:
            logger.info(f"{LogIcon.SETUP} 好友详情页 - 资料卡电话行不存在")
        return is_exist

    # 好友详情 - 获取资料卡电话标签
    def get_profile_phone_label(self) -> str:
        """ 好友详情 - 获取资料卡电话标签 """
        label = self.get_attribute(ContactDetailLocator.TV_PROFILE_PHONE_LABEL, "text")
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 好友详情页 - 获取资料卡电话标签: {label}")
        return label

    # 好友详情 - 获取资料卡电话号码文本
    def get_profile_phone_value(self) -> list[str]:
        """ 好友详情 - 获取资料卡电话号码文本 """
        val = self.get_attribute(ContactDetailLocator.TV_PROFILE_PHONE_VALUE, "text")
        val_list = val.split("、")
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 好友详情页 - 获取资料卡电话号码: {val_list}")
        return val_list

    # 电话资料卡 - 点击关闭按钮
    def click_phone_sheet_close(self) -> None:
        """ 电话资料卡 - 点击关闭按钮 """
        logger.info(f"{LogIcon.SETUP} 电话资料卡弹窗 - 点击关闭按钮")
        self.click(ContactDetailLocator.IV_CLOSE)

    # 电话资料卡 - 获取电话列表中的全部号码
    def get_sheet_phone_list(self) -> list[str]:
        """ 电话资料卡 - 获取电话列表中的全部号码 """
        phones = []
        elems = self.find_elements(ContactDetailLocator.TV_PHONE)
        for el in elems:
            phone = self.read_element_attr(el, "text")
            if phone:
                phones.append(phone)
        logger.info(f"{LogIcon.ACTION} 🧐 [Action - ContactDetail] 电话资料卡弹窗 - 当前电话列表: {phones}")
        return phones

    # 电话资料卡 - 点击指定索引的复制按钮
    def click_sheet_copy(self, index: int = 0) -> None:
        """ 电话资料卡 - 点击指定索引的复制按钮 """
        logger.info(f"{LogIcon.SETUP} 电话资料卡弹窗 - 准备点击第 {index} 个复制按钮")
        icons = self.find_elements(ContactDetailLocator.IV_COPY)
        if index < len(icons):
            logger.info(f"{LogIcon.SETUP} 电话资料卡弹窗 - 执行点击第 {index} 个复制按钮")
            self.click_element(icons[index], desc=f"电话资料卡复制按钮 #{index}")

    # 电话资料卡 - 点击指定索引的拨号按钮
    def click_sheet_call(self, index: int = 0) -> None:
        """ 电话资料卡 - 点击指定索引的拨号按钮 """
        logger.info(f"{LogIcon.SETUP} 电话资料卡弹窗 - 准备点击第 {index} 个拨号按钮")
        icons = self.find_elements(ContactDetailLocator.IV_CALL)
        if index < len(icons):
            logger.info(f"{LogIcon.SETUP} 电话资料卡弹窗 - 执行点击第 {index} 个拨号按钮")
            self.click_element(icons[index], desc=f"电话资料卡拨号按钮 #{index}")

    # 呼叫弹窗1 - 获取显示的电话号码
    def get_call_popup1_number(self) -> str:
        """ 呼叫弹窗1 - 获取显示的电话号码 """
        num = self.get_attribute(ContactDetailLocator.TV_NUMBER, "text")
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 呼叫弹窗1 - 获取号码: {num}")
        return num

    # 呼叫弹窗1 - 点击拨号
    def click_call_popup1_call(self) -> None:
        """ 呼叫弹窗1 - 点击拨号 """
        logger.info(f"{LogIcon.SETUP} 呼叫弹窗1 - 点击拨号")
        self.click(ContactDetailLocator.TV_CALL)

    # 呼叫弹窗1 - 点击复制
    def click_call_popup1_copy(self) -> None:
        """ 呼叫弹窗1 - 点击复制 """
        logger.info(f"{LogIcon.SETUP} 呼叫弹窗1 - 点击复制")
        self.click(ContactDetailLocator.TV_COPY)

    # 呼叫弹窗1 - 点击取消
    def click_call_popup1_cancel(self) -> None:
        """ 呼叫弹窗1 - 点击取消 """
        logger.info(f"{LogIcon.SETUP} 呼叫弹窗1 - 点击取消")
        self.click(ContactDetailLocator.TV_CANCEL_BTN)

    # 呼叫弹窗2 - 点击呼叫
    def click_call_popup2_call(self) -> None:
        """ 呼叫弹窗2 - 点击呼叫 """
        logger.info(f"{LogIcon.SETUP} 呼叫弹窗2 - 点击呼叫")
        self.click(ContactDetailLocator.CALL_TEXT)

    # 呼叫弹窗2 - 点击取消
    def click_call_popup2_cancel(self) -> None:
        """ 呼叫弹窗2 - 点击取消 """
        logger.info(f"{LogIcon.SETUP} 呼叫弹窗2 - 点击取消")
        self.click(ContactDetailLocator.CANCEL_TEXT)

    # ==============================================================
    # 更多页面
    # ==============================================================
    
    # 更多页面 - 点击推荐给朋友
    def click_recommend_to_friend(self) -> None:
        """ 更多页面 - 点击推荐给朋友 """
        logger.info(f"{LogIcon.SETUP} 更多页面 - 点击推荐给朋友")
        self.click(ContactDetailLocator.ROW_RECOMMEND)

    # 更多页面 - 点击黑名单
    def click_blacklist(self) -> None:
        """ 更多页面 - 点击黑名单 """
        logger.info(f"{LogIcon.SETUP} 更多页面 - 点击黑名单")
        self.click(ContactDetailLocator.ROW_BLACKLIST)
    
    # 更多页面 - 获取黑名单开关状态
    def is_block_switch_checked(self) -> bool:
        """ 好友资料 - 获取黑名单开关状态 """
        checked_str = self.get_attribute(ContactDetailLocator.SWITCH_BLACKLIST, 'checked')
        return str(checked_str).lower() == 'true'

    # 好友资料 - 设置当前好友的黑名单状态
    def set_contact_blocked(self, enable: bool = True) -> bool:
        """ 好友资料 - 设置当前好友的黑名单状态 (enable=True 为加入黑名单，enable=False 为移出黑名单) """
        action_name = "加入" if enable else "移出"
        logger.info(f"{LogIcon.SETUP} 好友资料 - 准备将好友{action_name}黑名单")
        try:
            self.click_iv_right()
            is_checked = self.is_block_switch_checked()
            if is_checked != enable:
                logger.info(f"{LogIcon.SETUP} 好友资料 - 切换黑名单开关为 {enable}")
                self.click(ContactDetailLocator.SWITCH_BLACKLIST)
                if self.is_element_exist(ContactDetailLocator.DIALOG_CONFIRM_BTN, timeout=1, expect_missing=True):
                    self.confirm_two_btn_comment()
            self.click_iv_back()
            logger.info(f"{LogIcon.SETUP} 好友资料 - 成功将好友{action_name}黑名单")
            return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 好友资料 - 将好友{action_name}黑名单失败: {e}")
            return False
    
    # 好友资料 - 从好友资料页面移出黑名单
    def remove_contact_from_blacklist(self) -> bool:
        """ 好友资料 - 从好友资料页面移出黑名单 """
        logger.info(f"{LogIcon.SETUP} 好友资料 - 准备从资料页移出黑名单")
        flag, text = self.is_black_cancel_layout_text()
        if not flag:
            logger.warning(f"{LogIcon.WARN} 好友资料 - 移出黑名单失败: {text}")
            return False
        logger.info(f"{LogIcon.SETUP} 好友资料 - 点击移出黑名单区域")
        self.click(ContactDetailLocator.BLACK_CANCEL_LAYOUT)
        if self.is_element_exist(ContactDetailLocator.DIALOG_CONFIRM_BTN, timeout=1, expect_missing=True):
            self.confirm_two_btn_comment()
            logger.info(f"{LogIcon.SETUP} 好友资料 - 成功将好友移出黑名单")
            return True
        else:
            logger.error(f"{LogIcon.FAIL} 好友资料 - 将好友移出黑名单失败: 缺少确认弹窗")
            return False

    # 好友资料 - 获取拉黑的标识
    def is_black_cancel_layout_text(self) -> tuple[bool, str]:
        """ 好友资料 - 获取拉黑的标识 """
        text = self.get_attribute(ContactDetailLocator.BLACK_CANCEL_LAYOUT_XPATH, "text")
        if not text:
            logger.warning(f"{LogIcon.WARN} 好友资料 - 拉黑的标识为空，好友可能没有被拉黑")
            return False, text
        logger.info(f"{LogIcon.FIND} 🧐 [Action - ContactDetail] 好友资料 - 获取拉黑的标识: {text}")
        return True, text

    # 更多页面 - 点击举报
    def click_report(self) -> None:
        """ 更多页面 - 点击举报 """
        logger.info(f"{LogIcon.SETUP} 更多页面 - 点击举报")
        self.click(ContactDetailLocator.CARD_REPORT)
