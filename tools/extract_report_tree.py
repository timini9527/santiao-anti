"""投诉菜单层级树抓取工具脚本（从 tests/report/ 迁出，仅用于线下手工抓取字典数据）。"""

import os
import time
import yaml
from appium.webdriver.common.appiumby import AppiumBy
from core.logger_utils import logger, LogIcon
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat.setting.chat_setting_page import ChatSettingPage
from pages.main.main_page import MainPage
from pages.report.report_page import ReportPage
from strategy.chat.chat_strategy import PRIVATE_USER1


def extract_report_tree(driver_sender) -> dict | list:
    """自动化遍历投诉菜单层级并导出为 YAML 文件。"""
    chat_list_page = ChatListPage(driver_sender)
    chat_setting_page = ChatSettingPage(driver_sender)
    report_page = ReportPage(driver_sender)

    try:
        chat_list_page.enter_chat(PRIVATE_USER1.name)
        chat_list_page.click_more_button()
        chat_setting_page.wait_for_setting_page_load()
        chat_setting_page.click_report()
        time.sleep(2)

        def safe_click_back() -> None:
            before_texts = [
                tv.text for tv in driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.TextView") if tv.text
            ]
            for _ in range(3):
                try:
                    report_page.click_back()
                    time.sleep(1.5)
                    after_texts = [
                        tv.text for tv in driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.TextView") if tv.text
                    ]
                    if before_texts != after_texts:
                        return
                    logger.warning(f"{LogIcon.WARN} 点击了返回按钮，但页面没变，重试...")
                    time.sleep(1)
                except Exception as e:
                    logger.warning(f"{LogIcon.WARN} 点击返回抛出异常: {e}")
                    time.sleep(1)
            raise RuntimeError("无法执行返回操作！")

        def dfs(current_level: int, parent_name: str = ""):
            end_time = time.time() + 5.0
            options = []
            ignore_texts = [
                "投诉", "返回", "提交", "下一步", parent_name,
                "请选择投诉该账号的原因：", "请选择投诉该群的原因：", "请选择投诉原因",
            ]
            while time.time() < end_time:
                if driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText"):
                    break
                text_views = driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.TextView")
                temp_options = []
                temp_ignore = ignore_texts.copy()
                if len(text_views) > 1:
                    first_text = text_views[1].text.strip()
                    if first_text not in temp_ignore:
                        temp_ignore.append(first_text)
                for tv in text_views:
                    text = tv.text.strip()
                    if text and text not in temp_ignore and text not in temp_options:
                        temp_options.append(text)
                if temp_options:
                    options = temp_options
                    break
                time.sleep(0.3)
            if not options:
                return []

            result_dict = {}
            leaf_list = []
            for option in options:
                level_texts = driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.TextView")
                before_texts = [tv.text for tv in level_texts if tv.text]
                locator = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{option}")')
                try:
                    driver_sender.find_element(*locator).click()
                    time.sleep(1.0)
                    after_texts = [
                        tv.text for tv in driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.TextView") if tv.text
                    ]
                    if not driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText") and before_texts == after_texts:
                        driver_sender.find_element(*locator).click()
                        time.sleep(1.0)
                except Exception as e:
                    logger.warning(f"{LogIcon.WARN} 无法点击 '{option}': {e}")
                    continue

                if driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText"):
                    safe_click_back()
                    leaf_list.append(option)
                    continue

                after_texts = [
                    tv.text for tv in driver_sender.find_elements(AppiumBy.CLASS_NAME, "android.widget.TextView") if tv.text
                ]
                if before_texts == after_texts:
                    leaf_list.append(option)
                    continue
                sub_tree = dfs(current_level + 1, option)
                result_dict[option] = sub_tree if sub_tree else []
                safe_click_back()

            if not result_dict and leaf_list:
                return leaf_list
            for leaf in leaf_list:
                result_dict[leaf] = []
            return result_dict

        tree = dfs(1)
        yaml_path = os.path.join(os.path.dirname(__file__), "report_tree_output.yaml")
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(tree, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        logger.info(f"{LogIcon.SUCCESS} 投诉树抓取完成，已保存至: {yaml_path}")
        return tree
    finally:
        try:
            MainPage(driver_sender).go_to_main_page()
        except Exception:
            pass

