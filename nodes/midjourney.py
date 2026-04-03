"""
LTG Midjourney节点
Midjourney使用异步任务模式:
1. 提交任务 (Imagine/Blend/Action) → 获得 task_id
2. 轮询查询任务状态 → 获取结果图片

接口路径:
- 提交Imagine: POST /mj/submit/imagine
- 提交Action: POST /mj/submit/action
- 查询任务:   GET  /mj/task/{id}/fetch
"""

import time
from .api_utils import api_request, download_image, images_to_tensor, tensor_to_pil, image_to_base64


class LTGMidjourneyImagine:
    """
    Midjourney Imagine 任务提交节点
    提交文生图任务并轮询等待结果
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "config": ("LTG_CONFIG",),
                "prompt": ("STRING", {
                    "default": "a futuristic city at sunset, cyberpunk style --ar 16:9 --v 6.1",
                    "multiline": True,
                    "tooltip": "MJ提示词，支持 --ar --v --s --c 等MJ参数",
                }),
            },
            "optional": {
                "base_images": ("IMAGE", {
                    "tooltip": "垫图(可选，最多5张，用于Blend混合)",
                }),
                "max_wait": ("INT", {
                    "default": 300,
                    "min": 60,
                    "max": 600,
                    "tooltip": "最大等待时间(秒)",
                }),
                "poll_interval": ("INT", {
                    "default": 8,
                    "min": 3,
                    "max": 30,
                    "tooltip": "轮询间隔(秒)",
                }),
                "notify_hook": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "tooltip": "回调通知地址(可选)",
                }),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING", "STRING", "STRING",)
    RETURN_NAMES = ("images", "task_id", "image_url", "cost_info",)
    FUNCTION = "imagine"
    CATEGORY = "⚡ LTG/Midjourney"
    DESCRIPTION = "提交Midjourney Imagine任务，自动等待生成完成"

    def imagine(self, config, prompt, base_images=None,
                max_wait=300, poll_interval=8, notify_hook=""):

        base_url = config["base_url"]
        api_key = config["api_key"]

        # 判断是Imagine还是Blend
        if base_images is not None and base_images.shape[0] >= 2:
            return self._blend(base_url, api_key, base_images, prompt,
                               max_wait, poll_interval, notify_hook)

        # 构建Imagine请求
        payload = {
            "prompt": prompt,
        }

        # 如果有单张垫图，作为图片引用
        if base_images is not None and base_images.shape[0] == 1:
            pil_imgs = tensor_to_pil(base_images)
            b64 = image_to_base64(pil_imgs[0])
            payload["base64"] = f"data:image/png;base64,{b64}"

        if notify_hook.strip():
            payload["notifyHook"] = notify_hook.strip()

        # 提交任务
        result = api_request(base_url, api_key, "/mj/submit/imagine", payload)
        task_id = self._extract_task_id(result)

        if not task_id:
            raise RuntimeError(f"未获取到任务ID，响应: {result}")

        print(f"[LTG] MJ Imagine 任务已提交: {task_id}")

        # 轮询等待结果
        final = self._poll_task(base_url, api_key, task_id, max_wait, poll_interval)

        # 提取图片
        image_url = self._extract_image_url(final)
        if not image_url:
            raise RuntimeError(f"任务完成但未获取到图片URL，响应: {final}")

        img = download_image(image_url)
        tensor = images_to_tensor([img])

        cost_info = "$0.2800"
        print(f"[LTG] 💰 {cost_info}")
        return (tensor, task_id, image_url, cost_info)

    def _blend(self, base_url, api_key, base_images, prompt,
               max_wait, poll_interval, notify_hook):
        """Blend混合模式"""
        pil_imgs = tensor_to_pil(base_images)

        base64_list = []
        for img in pil_imgs[:5]:  # 最多5张
            b64 = image_to_base64(img)
            base64_list.append(f"data:image/png;base64,{b64}")

        payload = {
            "base64Array": base64_list,
        }

        # 从prompt中提取dimensions参数
        if "--ar" in prompt:
            payload["dimensions"] = prompt  # 让API自己解析

        if notify_hook.strip():
            payload["notifyHook"] = notify_hook.strip()

        result = api_request(base_url, api_key, "/mj/submit/blend", payload)
        task_id = self._extract_task_id(result)

        if not task_id:
            raise RuntimeError(f"Blend任务提交失败，响应: {result}")

        print(f"[LTG] MJ Blend 任务已提交: {task_id}")
        final = self._poll_task(base_url, api_key, task_id, max_wait, poll_interval)

        image_url = self._extract_image_url(final)
        if not image_url:
            raise RuntimeError(f"Blend完成但未获取到图片，响应: {final}")

        img = download_image(image_url)
        tensor = images_to_tensor([img])

        cost_info = "$0.2800"
        print(f"[LTG] 💰 {cost_info}")
        return (tensor, task_id, image_url, cost_info)

    def _extract_task_id(self, result):
        """从提交响应中提取任务ID"""
        # 格式1: {"result": "task_id_xxx"}
        if isinstance(result.get("result"), str):
            return result["result"]
        # 格式2: {"data": {"id": "xxx"}} 或 {"data": "task_id"}
        data = result.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, dict):
            return data.get("id") or data.get("taskId") or data.get("task_id")
        # 格式3: {"id": "xxx"}
        return result.get("id") or result.get("taskId")

    def _poll_task(self, base_url, api_key, task_id, max_wait, interval):
        """轮询MJ任务状态"""
        elapsed = 0
        endpoint = f"/mj/task/{task_id}/fetch"

        while elapsed < max_wait:
            try:
                result = api_request(base_url, api_key, endpoint, {}, method="GET")
            except Exception as e:
                print(f"[LTG] 查询出错，重试: {e}")
                time.sleep(interval)
                elapsed += interval
                continue

            status = (
                result.get("status", "")
                or result.get("data", {}).get("status", "")
            ).upper()

            progress = result.get("progress", "")
            print(f"[LTG] MJ任务 {task_id}: 状态={status}, 进度={progress}")

            if status == "SUCCESS":
                return result
            elif status in ("FAILURE", "FAILED", "ERROR"):
                fail_reason = (
                    result.get("failReason")
                    or result.get("data", {}).get("failReason", "未知错误")
                )
                raise RuntimeError(f"MJ任务失败: {fail_reason}")

            time.sleep(interval)
            elapsed += interval

        raise RuntimeError(f"MJ任务超时 ({max_wait}s)")

    def _extract_image_url(self, result):
        """从结果中提取图片URL"""
        # 格式1: {"imageUrl": "https://..."}
        url = result.get("imageUrl")
        if url:
            return url

        # 格式2: {"data": {"imageUrl": "..."}}
        data = result.get("data", {})
        if isinstance(data, dict):
            url = data.get("imageUrl") or data.get("image_url")
            if url:
                return url

        # 格式3: properties中
        props = result.get("properties", {})
        if isinstance(props, dict):
            return props.get("imageUrl")

        return None


class LTGMidjourneyAction:
    """
    Midjourney Action 节点
    对已有MJ任务结果执行操作: U1-U4(放大), V1-V4(变体),
    Reroll(重新生成), Pan(平移), Zoom(缩放) 等
    """

    ACTION_CHOICES = [
        "U1", "U2", "U3", "U4",
        "V1", "V2", "V3", "V4",
        "Reroll",
        "⬅️", "➡️", "⬆️", "⬇️",
        "Zoom Out 2x", "Zoom Out 1.5x",
        "Vary (Strong)", "Vary (Subtle)",
        "Upscale (2x)", "Upscale (4x)",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "config": ("LTG_CONFIG",),
                "task_id": ("STRING", {
                    "default": "",
                    "tooltip": "原始Imagine任务的task_id",
                }),
                "action": (cls.ACTION_CHOICES, {
                    "default": "U1",
                    "tooltip": "要执行的MJ操作",
                }),
            },
            "optional": {
                "custom_id": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "tooltip": "自定义按钮customId(高级，覆盖action)",
                }),
                "max_wait": ("INT", {
                    "default": 300,
                    "min": 60,
                    "max": 600,
                }),
                "poll_interval": ("INT", {
                    "default": 8,
                    "min": 3,
                    "max": 30,
                }),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING", "STRING", "STRING",)
    RETURN_NAMES = ("images", "new_task_id", "image_url", "cost_info",)
    FUNCTION = "do_action"
    CATEGORY = "⚡ LTG/Midjourney"
    DESCRIPTION = "对MJ结果执行操作(放大U/变体V/重绘等)"

    # Action名到MJ按钮customId的映射
    ACTION_MAP = {
        "U1": "MJ::JOB::upsample::1",
        "U2": "MJ::JOB::upsample::2",
        "U3": "MJ::JOB::upsample::3",
        "U4": "MJ::JOB::upsample::4",
        "V1": "MJ::JOB::variation::1",
        "V2": "MJ::JOB::variation::2",
        "V3": "MJ::JOB::variation::3",
        "V4": "MJ::JOB::variation::4",
        "Reroll": "MJ::JOB::reroll::0",
    }

    def do_action(self, config, task_id, action,
                  custom_id="", max_wait=300, poll_interval=8):

        base_url = config["base_url"]
        api_key = config["api_key"]

        # 确定customId
        if custom_id.strip():
            actual_custom_id = custom_id.strip()
        else:
            actual_custom_id = self.ACTION_MAP.get(action, action)

        payload = {
            "taskId": task_id.strip(),
            "customId": actual_custom_id,
        }

        result = api_request(base_url, api_key, "/mj/submit/action", payload)
        new_task_id = self._extract_task_id(result)

        if not new_task_id:
            raise RuntimeError(f"Action提交失败，响应: {result}")

        print(f"[LTG] MJ Action '{action}' 已提交: {new_task_id}")

        # 复用Imagine的轮询逻辑
        imagine_node = LTGMidjourneyImagine()
        final = imagine_node._poll_task(base_url, api_key, new_task_id,
                                        max_wait, poll_interval)

        image_url = imagine_node._extract_image_url(final)
        if not image_url:
            raise RuntimeError(f"Action完成但未获取到图片，响应: {final}")

        img = download_image(image_url)
        tensor = images_to_tensor([img])

        cost_info = "$0.2800"
        print(f"[LTG] 💰 {cost_info}")
        return (tensor, new_task_id, image_url, cost_info)

    def _extract_task_id(self, result):
        if isinstance(result.get("result"), str):
            return result["result"]
        data = result.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, dict):
            return data.get("id") or data.get("taskId")
        return result.get("id") or result.get("taskId")


class LTGMidjourneyQuery:
    """
    Midjourney 任务查询节点
    查询已有任务的状态和结果
    可用于手动检查任务进度或获取之前生成的图片
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "config": ("LTG_CONFIG",),
                "task_id": ("STRING", {
                    "default": "",
                    "tooltip": "要查询的任务ID",
                }),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING", "STRING", "STRING",)
    RETURN_NAMES = ("images", "status", "image_url", "task_info",)
    FUNCTION = "query"
    CATEGORY = "⚡ LTG/Midjourney"
    DESCRIPTION = "查询MJ任务状态，获取结果图片"

    def query(self, config, task_id):
        import json

        base_url = config["base_url"]
        api_key = config["api_key"]

        endpoint = f"/mj/task/{task_id.strip()}/fetch"
        result = api_request(base_url, api_key, endpoint, {}, method="GET")

        status = (
            result.get("status", "UNKNOWN")
            or result.get("data", {}).get("status", "UNKNOWN")
        )

        imagine_node = LTGMidjourneyImagine()
        image_url = imagine_node._extract_image_url(result) or ""
        task_info = json.dumps(result, ensure_ascii=False, indent=2)

        # 如果有图片，下载它
        if image_url:
            img = download_image(image_url)
            tensor = images_to_tensor([img])
        else:
            import torch
            tensor = torch.zeros(1, 64, 64, 3)

        return (tensor, status, image_url, task_info)
