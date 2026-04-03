"""
LTG API通用工具模块
处理HTTP请求、图片下载、Tensor转换等共用逻辑
"""

import json
import time
import io
import requests
import numpy as np
from PIL import Image
import torch


def api_request(base_url, api_key, endpoint, payload, method="POST", timeout=120):
    """
    向API发送请求

    Args:
        base_url: API基础地址，如 https://api.sydney-ai.com
        api_key: API密钥
        endpoint: 接口路径，如 /v1/images/generations
        payload: 请求体 dict
        method: HTTP方法
        timeout: 超时时间(秒)

    Returns:
        dict: 响应JSON
    """
    url = f"{base_url.rstrip('/')}{endpoint}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        if method.upper() == "POST":
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        elif method.upper() == "GET":
            resp = requests.get(url, headers=headers, params=payload, timeout=timeout)
        else:
            raise ValueError(f"不支持的HTTP方法: {method}")

        resp.raise_for_status()
        return resp.json()

    except requests.exceptions.Timeout:
        raise RuntimeError(f"请求超时 ({timeout}s): {url}")
    except requests.exceptions.HTTPError as e:
        error_detail = ""
        try:
            error_detail = resp.json()
        except Exception:
            error_detail = resp.text[:500]
        raise RuntimeError(f"API请求失败 [{resp.status_code}]: {error_detail}")
    except requests.exceptions.ConnectionError:
        raise RuntimeError(f"无法连接到API服务器: {url}")


def download_image(url, timeout=60):
    """
    下载图片并转换为PIL.Image

    Args:
        url: 图片URL
        timeout: 超时时间

    Returns:
        PIL.Image: RGB格式图片
    """
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    img = Image.open(io.BytesIO(resp.content))
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


def pil_to_tensor(img):
    """
    将PIL.Image转换为ComfyUI使用的Tensor格式
    格式: (batch, height, width, channels)，值范围 [0, 1]

    Args:
        img: PIL.Image (RGB)

    Returns:
        torch.Tensor: shape (1, H, W, 3), dtype float32
    """
    arr = np.array(img).astype(np.float32) / 255.0
    tensor = torch.from_numpy(arr).unsqueeze(0)  # (1, H, W, 3)
    return tensor


def images_to_tensor(images):
    """
    将多张PIL.Image合并为一个batch tensor

    Args:
        images: list of PIL.Image

    Returns:
        torch.Tensor: shape (N, H, W, 3)
    """
    tensors = [pil_to_tensor(img) for img in images]
    return torch.cat(tensors, dim=0)


def tensor_to_pil(tensor):
    """
    将ComfyUI Tensor转换为PIL.Image列表

    Args:
        tensor: shape (N, H, W, 3)

    Returns:
        list of PIL.Image
    """
    images = []
    for i in range(tensor.shape[0]):
        arr = tensor[i].cpu().numpy()
        arr = (arr * 255).clip(0, 255).astype(np.uint8)
        images.append(Image.fromarray(arr))
    return images


def image_to_base64(img, format="PNG"):
    """
    将PIL.Image编码为base64字符串

    Args:
        img: PIL.Image
        format: 图片格式

    Returns:
        str: base64编码的图片
    """
    import base64
    buf = io.BytesIO()
    img.save(buf, format=format)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def poll_task(base_url, api_key, endpoint, task_id=None, params=None,
              max_wait=300, interval=5):
    """
    轮询异步任务状态直到完成

    Args:
        base_url: API基础地址
        api_key: API密钥
        endpoint: 查询接口路径
        task_id: 任务ID (会拼接到endpoint后面)
        params: 额外查询参数
        max_wait: 最大等待时间(秒)
        interval: 轮询间隔(秒)

    Returns:
        dict: 最终响应
    """
    full_endpoint = f"{endpoint}/{task_id}" if task_id else endpoint
    elapsed = 0

    while elapsed < max_wait:
        result = api_request(base_url, api_key, full_endpoint, params or {}, method="GET")

        # 兼容多种状态字段
        status = (
            result.get("status")
            or result.get("data", {}).get("status")
            or result.get("properties", {}).get("status")
            or ""
        ).upper()

        if status in ("SUCCESS", "COMPLETED", "COMPLETE", "FINISHED"):
            return result
        elif status in ("FAILED", "ERROR", "FAILURE"):
            fail_reason = result.get("failReason") or result.get("data", {}).get("failReason", "未知错误")
            raise RuntimeError(f"任务失败: {fail_reason}")

        time.sleep(interval)
        elapsed += interval

    raise RuntimeError(f"任务超时 ({max_wait}s), 最后状态: {status}")
