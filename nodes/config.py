"""
LTG API配置节点
Base URL已锁定，只需填写API Key
"""

import os
import json

BASE_URL = "https://api.sydney-ai.com"
CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")


def _load_saved_key():
    """读取已保存的API Key"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("api_key", "")
        except Exception:
            pass
    return ""


def _save_key(api_key):
    """保存API Key到文件"""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"api_key": api_key}, f, indent=2)
    except Exception as e:
        print(f"[LTG] 保存配置失败: {e}")


class LTGAPIConfig:
    """
    配置节点 - 只需填写API Key，自动保存
    """

    @classmethod
    def INPUT_TYPES(cls):
        saved_key = _load_saved_key()
        return {
            "required": {
                "api_key": ("STRING", {
                    "default": saved_key if saved_key else "sk-xxxxx",
                    "multiline": False,
                    "tooltip": "你的API Key",
                }),
            },
        }

    RETURN_TYPES = ("LTG_CONFIG",)
    RETURN_NAMES = ("config",)
    FUNCTION = "create_config"
    CATEGORY = "⚡ LTG"
    DESCRIPTION = "填写API Key即可使用（自动保存，下次无需重填）"

    def create_config(self, api_key):
        api_key = api_key.strip()
        _save_key(api_key)

        config = {
            "base_url": BASE_URL,
            "api_key": api_key,
        }
        return (config,)
