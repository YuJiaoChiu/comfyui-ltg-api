"""
LTG图像生成节点 (DALL-E / images/generations 格式)
模型名和价格基于实际定价
"""

import time
from .api_utils import api_request, download_image, images_to_tensor, tensor_to_pil, image_to_base64


# 显示名 → 实际模型ID
MODEL_MAP = {
    "Nano Banana Pro":   "nano-banana-pro",
    "Nano Banana 2":     "nano-banana-2",
}

MODEL_CHOICES = list(MODEL_MAP.keys())

# 每张价格 (美元)
PRICE_PER_IMAGE = {
    "Nano Banana Pro":   0.354,
    "Nano Banana 2":     0.254,
}

# 不再需要异步模型
ASYNC_MODELS = set()

SIZE_CHOICES = [
    "1024x1024",
    "1024x1536",
    "1536x1024",
    "512x512",
    "768x768",
    "1024x1792",
    "1792x1024",
    "auto",
]


class LTGImageGenerate:
    """
    通用图像生成节点
    同步模型走 /v1/images/generations
    异步模型走 /v1/videos 提交 + 轮询
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "config": ("LTG_CONFIG",),
                "prompt": ("STRING", {
                    "default": "a cute rabbit wearing a blue scarf, cartoon style",
                    "multiline": True,
                    "tooltip": "图像描述提示词",
                }),
                "model": (MODEL_CHOICES, {
                    "default": "Nano Banana Pro",
                    "tooltip": "选择模型（括号内为单张价格）",
                }),
                "size": (SIZE_CHOICES, {
                    "default": "1024x1024",
                    "tooltip": "图片尺寸",
                }),
                "n": ("INT", {
                    "default": 1,
                    "min": 1,
                    "max": 4,
                    "tooltip": "生成图片数量",
                }),
            },
            "optional": {
                "custom_model": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "tooltip": "自定义模型名(不为空时覆盖model选择)",
                }),
                "quality": (["standard", "hd"], {
                    "default": "standard",
                }),
                "negative_prompt": ("STRING", {
                    "default": "",
                    "multiline": True,
                }),
                "reference_image": ("IMAGE", {
                    "tooltip": "参考图片(图片编辑模式)",
                }),
                "max_wait": ("INT", {
                    "default": 180,
                    "min": 30,
                    "max": 600,
                    "tooltip": "异步模型最大等待秒数",
                }),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING", "STRING",)
    RETURN_NAMES = ("images", "image_urls", "cost_info",)
    FUNCTION = "generate"
    CATEGORY = "⚡ LTG/图像生成"
    DESCRIPTION = "通用图像生成，支持 Nano Banana / Pro Async / GPT-4o-image / Flux 等"

    def generate(self, config, prompt, model, size, n,
                 custom_model="", quality="standard", negative_prompt="",
                 reference_image=None, max_wait=180):
        base_url = config["base_url"]
        api_key = config["api_key"]

        actual_model = custom_model.strip() if custom_model.strip() else MODEL_MAP.get(model, model)

        # 图片编辑模式
        if reference_image is not None:
            return self._edit_image(base_url, api_key, actual_model, prompt,
                                    size, n, quality, reference_image, model)

        # 异步模型走 /v1/videos 接口
        if actual_model in ASYNC_MODELS:
            return self._async_generate(base_url, api_key, actual_model, prompt,
                                        size, max_wait, model, reference_image)

        # 同步模型走 /v1/images/generations
        payload = {
            "model": actual_model,
            "prompt": prompt,
            "size": size,
            "n": n,
        }
        if quality == "hd":
            payload["quality"] = "hd"
        if negative_prompt.strip():
            payload["negative_prompt"] = negative_prompt.strip()

        result = api_request(base_url, api_key, "/v1/images/generations", payload, timeout=180)
        image_urls = self._extract_urls(result)

        if not image_urls:
            raise RuntimeError(f"未获取到图片URL，响应: {result}")

        pil_images = [download_image(url) for url in image_urls]
        tensor = images_to_tensor(pil_images)
        urls_str = "\n".join(image_urls)

        unit_price = PRICE_PER_IMAGE.get(model, 0)
        total_cost = unit_price * len(image_urls)
        cost_info = f"${total_cost:.4f}"
        print(f"[LTG] 💰 {cost_info} | {model}")

        return (tensor, urls_str, cost_info)

    def _async_generate(self, base_url, api_key, actual_model, prompt,
                        size, max_wait, display_name, reference_image=None):
        """异步模型: POST /v1/videos 提交, GET /v1/videos/{id} 轮询"""
        import requests as req

        url = f"{base_url}/v1/videos"
        headers = {
            "Authorization": f"Bearer {api_key}",
        }

        # 用 multipart/form-data 提交
        form_data = {
            "model": actual_model,
            "prompt": prompt,
            "size": size.replace("x", ":") if "x" in size else size,
        }

        # 如果有参考图
        if reference_image is not None:
            pil_imgs = tensor_to_pil(reference_image)
            b64 = image_to_base64(pil_imgs[0])
            form_data["input_reference"] = f"data:image/png;base64,{b64}"

        resp = req.post(url, headers=headers, data=form_data, timeout=60)
        resp.raise_for_status()
        result = resp.json()

        # 提取任务ID
        task_id = (
            result.get("id")
            or result.get("data", {}).get("id", "")
            or result.get("result", "")
        )
        if not task_id:
            raise RuntimeError(f"异步任务提交失败: {result}")

        print(f"[LTG] 异步任务已提交: {task_id}")

        # 轮询
        elapsed = 0
        interval = 5
        while elapsed < max_wait:
            time.sleep(interval)
            elapsed += interval

            query_url = f"{base_url}/v1/videos/{task_id}"
            qr = req.get(query_url, headers=headers, timeout=30)
            qr.raise_for_status()
            qdata = qr.json()

            status = str(qdata.get("status", "")).upper()
            print(f"[LTG] 任务 {task_id}: {status} ({elapsed}s)")

            if status in ("SUCCESS", "COMPLETED", "COMPLETE", "FINISHED"):
                # 提取图片URL
                image_url = (
                    qdata.get("url")
                    or qdata.get("imageUrl")
                    or qdata.get("data", {}).get("url", "")
                    or qdata.get("data", {}).get("imageUrl", "")
                )
                if not image_url:
                    # 尝试从 results 列表提取
                    results = qdata.get("results", []) or qdata.get("data", {}).get("results", [])
                    if results and isinstance(results[0], dict):
                        image_url = results[0].get("url", "")

                if not image_url:
                    raise RuntimeError(f"任务完成但无图片URL: {qdata}")

                img = download_image(image_url)
                tensor = images_to_tensor([img])
                unit_price = PRICE_PER_IMAGE.get(display_name, 0)
                cost_info = f"${unit_price:.4f}"
                print(f"[LTG] 💰 {cost_info} | {display_name}")
                return (tensor, image_url, cost_info)

            elif status in ("FAILED", "ERROR", "FAILURE"):
                reason = qdata.get("failReason", qdata.get("error", "未知"))
                cost_info = "$0.0000 (失败不扣费)"
                print(f"[LTG] 任务失败: {reason}")
                import torch
                return (torch.zeros(1, 64, 64, 3), "", cost_info)

        raise RuntimeError(f"异步任务超时 ({max_wait}s)")

    def _edit_image(self, base_url, api_key, model, prompt, size, n,
                    quality, reference_image, display_name=""):
        """图片编辑模式"""
        pil_images = tensor_to_pil(reference_image)
        ref_b64 = image_to_base64(pil_images[0])

        payload = {
            "model": model,
            "prompt": prompt,
            "size": size,
            "n": n,
            "image": f"data:image/png;base64,{ref_b64}",
        }
        if quality == "hd":
            payload["quality"] = "hd"

        result = api_request(base_url, api_key, "/v1/images/edits", payload, timeout=180)
        image_urls = self._extract_urls(result)

        if not image_urls:
            raise RuntimeError(f"未获取到编辑结果: {result}")

        pil_results = [download_image(url) for url in image_urls]
        tensor = images_to_tensor(pil_results)
        urls_str = "\n".join(image_urls)

        unit_price = PRICE_PER_IMAGE.get(display_name, 0)
        total_cost = unit_price * len(image_urls)
        cost_info = f"${total_cost:.4f}"
        print(f"[LTG] 💰 {cost_info} | {display_name}")
        return (tensor, urls_str, cost_info)

    def _extract_urls(self, result):
        """从多种响应格式中提取图片URL"""
        urls = []
        # {"data": [{"url": "..."}]}
        if isinstance(result.get("data"), list):
            for item in result["data"]:
                if isinstance(item, dict) and "url" in item:
                    urls.append(item["url"])
        # {"data": {"images": [{"url": "..."}]}}
        if not urls and isinstance(result.get("data"), dict):
            for item in result["data"].get("images", []):
                if isinstance(item, dict) and "url" in item:
                    urls.append(item["url"])
        if not urls and isinstance(result, list):
            for item in result:
                if isinstance(item, dict) and "url" in item:
                    urls.append(item["url"])
        return urls
