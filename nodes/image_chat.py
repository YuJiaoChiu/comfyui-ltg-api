"""
LTG图像聊天节点 (Chat格式)
使用 /v1/chat/completions 接口生成图片
"""

import json
import re
from .api_utils import (
    api_request, download_image, images_to_tensor,
    tensor_to_pil, image_to_base64
)

CHAT_MODEL_MAP = {
    "Nano Banana Pro":   "nano-banana-pro",
    "Nano Banana 2":     "nano-banana-2",
}

CHAT_MODEL_CHOICES = list(CHAT_MODEL_MAP.keys())

CHAT_PRICE = {
    "Nano Banana Pro":   0.354,
    "Nano Banana 2":     0.254,
}


class LTGImageChat:
    """
    图像聊天生成节点
    通过 chat/completions 接口实现图像生成
    支持传入参考图片进行风格迁移、编辑等
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "config": ("LTG_CONFIG",),
                "prompt": ("STRING", {
                    "default": "Generate an image: a cute rabbit in watercolor style",
                    "multiline": True,
                }),
                "model": (CHAT_MODEL_CHOICES, {
                    "default": "Nano Banana Pro",
                }),
            },
            "optional": {
                "custom_model": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "tooltip": "自定义模型名(覆盖model)",
                }),
                "input_image": ("IMAGE", {
                    "tooltip": "输入图片(图生图/编辑/风格迁移)",
                }),
                "system_prompt": ("STRING", {
                    "default": "You are a helpful assistant that generates images.",
                    "multiline": True,
                }),
                "temperature": ("FLOAT", {
                    "default": 0.7,
                    "min": 0.0,
                    "max": 2.0,
                    "step": 0.1,
                }),
                "max_tokens": ("INT", {
                    "default": 4096,
                    "min": 256,
                    "max": 16384,
                }),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING", "STRING", "STRING",)
    RETURN_NAMES = ("images", "image_urls", "text_response", "cost_info",)
    FUNCTION = "generate"
    CATEGORY = "⚡ LTG/图像生成"
    DESCRIPTION = "Chat格式生成图像，支持传入参考图做图生图"

    def generate(self, config, prompt, model,
                 custom_model="", input_image=None,
                 system_prompt="You are a helpful assistant that generates images.",
                 temperature=0.7, max_tokens=4096):

        base_url = config["base_url"]
        api_key = config["api_key"]
        actual_model = custom_model.strip() if custom_model.strip() else CHAT_MODEL_MAP.get(model, model)

        messages = []
        if system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt.strip()})

        if input_image is not None:
            pil_images = tensor_to_pil(input_image)
            img_b64 = image_to_base64(pil_images[0])
            user_content = [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
                {"type": "text", "text": prompt}
            ]
            messages.append({"role": "user", "content": user_content})
        else:
            messages.append({"role": "user", "content": prompt})

        payload = {
            "model": actual_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        result = api_request(base_url, api_key, "/v1/chat/completions", payload, timeout=180)

        text_response = ""
        image_urls = []

        choices = result.get("choices", [])
        if not choices:
            choices = result.get("data", {}).get("choices", [])

        for choice in choices:
            msg = choice.get("message", {})
            content = msg.get("content", "")

            if isinstance(content, str):
                text_response += content
                urls = re.findall(r'https?://[^\s\)\"\']+\.(?:png|jpg|jpeg|webp|gif)', content)
                image_urls.extend(urls)
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict):
                        if block.get("type") == "text":
                            text_response += block.get("text", "")
                        elif block.get("type") == "image_url":
                            url = block.get("image_url", {}).get("url", "")
                            if url and not url.startswith("data:"):
                                image_urls.append(url)

        if image_urls:
            pil_images = []
            for url in image_urls:
                try:
                    img = download_image(url)
                    pil_images.append(img)
                except Exception as e:
                    print(f"[LTG] 下载图片失败: {url}, 错误: {e}")

            if pil_images:
                tensor = images_to_tensor(pil_images)
                urls_str = "\n".join(image_urls)
                unit_price = CHAT_PRICE.get(model, 0)
                total_cost = unit_price * len(pil_images)
                cost_info = f"${total_cost:.4f}"
                print(f"[LTG] 💰 {cost_info} | {model}")
                return (tensor, urls_str, text_response, cost_info)

        import torch
        empty_tensor = torch.zeros(1, 64, 64, 3)
        return (empty_tensor, "", text_response, "$0.0000")
