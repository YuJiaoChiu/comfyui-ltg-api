"""
ComfyUI-LTG-API - LTG API中转图像生成插件
通过API中转服务调用多种AI图像生成模型
支持: nano-banana, GPT-4o-image, Midjourney, Flux, Ideogram, Seedream, Kling 等
"""

from .nodes.image_generate import LTGImageGenerate
from .nodes.midjourney import LTGMidjourneyImagine, LTGMidjourneyAction, LTGMidjourneyQuery
from .nodes.image_chat import LTGImageChat
from .nodes.config import LTGAPIConfig

NODE_CLASS_MAPPINGS = {
    "LTGAPIConfig": LTGAPIConfig,
    "LTGImageGenerate": LTGImageGenerate,
    "LTGImageChat": LTGImageChat,
    "LTGMidjourneyImagine": LTGMidjourneyImagine,
    "LTGMidjourneyAction": LTGMidjourneyAction,
    "LTGMidjourneyQuery": LTGMidjourneyQuery,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "LTGAPIConfig": "⚡ LTG API Config",
    "LTGImageGenerate": "⚡ LTG Image Generate",
    "LTGImageChat": "⚡ LTG Image Chat",
    "LTGMidjourneyImagine": "⚡ LTG MJ Imagine",
    "LTGMidjourneyAction": "⚡ LTG MJ Action",
    "LTGMidjourneyQuery": "⚡ LTG MJ Query",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
