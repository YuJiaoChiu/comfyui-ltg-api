# ComfyUI-LTG-API

一个把中转图像 API 接进 ComfyUI 的轻量自定义节点包。

如果你平时已经在用 `api.sydney-ai.com` 这一类中转服务，又希望把文生图、图生图、Midjourney 操作直接放进 ComfyUI 工作流里，这个项目就是为这种场景写的。它尽量把配置压到最少，只保留真正会用到的节点和参数，让你可以更专注在工作流本身，而不是反复切平台、复制提示词、手动查任务状态。

目前项目内置了 `Nano Banana Pro / Nano Banana 2` 的下拉选项，同时保留了 `custom_model` 字段，方便你在中转站新增模型时直接填写模型名继续使用。对我来说，这个项目最重要的一点不是“支持了多少模型”，而是它真的能把一套图像生成流程比较顺手地留在 ComfyUI 里。

## 这项目能做什么

- 在 ComfyUI 里直接调用图像生成接口，不用来回切网页或脚本。
- 支持普通文生图，也支持带参考图的图像编辑。
- 支持基于 `chat/completions` 的图像生成玩法，适合做更自然的图像指令输入。
- 支持 Midjourney 的 `Imagine / Blend / Action / Query` 流程。
- 节点会返回图片、图片 URL、文本响应和简单费用信息，方便接进后续工作流。
- API Key 会自动保存到本地 `config.json`，下次打开 ComfyUI 不用重新填。

## 内置节点

### `LTG API Config`

配置节点。当前版本里 `Base URL` 已经固定为：

```text
https://api.sydney-ai.com
```

所以你只需要填写 `API Key` 即可。

### `LTG Image Generate`

走 `/v1/images/generations` 或 `/v1/images/edits` 的图像生成节点。

适合这些场景：

- 直接文生图
- 传入参考图做图像编辑
- 指定尺寸、数量、画质
- 使用 `custom_model` 覆盖默认模型

### `LTG Image Chat`

走 `/v1/chat/completions` 的图像生成节点。

适合这些场景：

- 用更自然的描述方式生成图片
- 输入参考图做风格迁移或改图
- 同时拿到文字响应和图片结果

### `LTG MJ Imagine`

提交 Midjourney 任务并自动轮询结果，适合：

- 普通 MJ 文生图
- 单张垫图生成
- 多图 Blend

### `LTG MJ Action`

对已有 Midjourney 结果继续操作，支持常见动作，例如：

- `U1 ~ U4`
- `V1 ~ V4`
- `Reroll`
- 自定义 `customId`

### `LTG MJ Query`

用任务 ID 查询 Midjourney 当前状态和结果，适合：

- 工作流里单独拉出查询步骤
- 排查任务卡住、失败或等待中的情况

## 当前模型支持说明

项目里“内置下拉选项”和“可通过自定义模型调用”是两回事，这里单独说清楚：

- 当前下拉框内置模型：`Nano Banana Pro`、`Nano Banana 2`
- 通过 `custom_model` 可以手动填写模型名
- 能否成功调用，取决于你的中转服务是否兼容对应接口

也就是说，如果你的中转站已经支持别的图像模型，比如 `gpt-4o-image`、`gpt-image-1`、`flux`、`ideogram`、`seedream` 等，只要接口兼容，通常都可以先直接在 `custom_model` 里尝试，不一定要等插件更新下拉列表。

## 安装方式

### 方式一：手动安装

把仓库克隆到 `ComfyUI/custom_nodes/` 目录下：

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/YuJiaoChiu/comfyui-ltg-api.git
cd comfyui-ltg-api
pip install -r requirements.txt
```

安装完成后重启 ComfyUI。

### 方式二：直接复制文件夹

如果你不想走 git，也可以直接把整个 `comfyui-ltg-api` 文件夹放进：

```text
ComfyUI/custom_nodes/
```

然后执行依赖安装：

```bash
pip install -r requirements.txt
```

## 依赖

项目依赖很轻，只需要：

- `requests`
- `Pillow`

如果你的 ComfyUI 环境本身已经正常可用，通常安装起来不会折腾太久。

## 快速开始

### 1. 配置 API Key

拖入 `LTG API Config` 节点，填入你的 API Key。

这个 Key 会被保存到本地 `config.json`，方便下次直接继续用。这个文件已经被 `.gitignore` 忽略，不会默认提交到仓库。

### 2. 最简单的文生图流程

```text
[LTG API Config] -> [LTG Image Generate] -> [Preview Image]
```

推荐先用一个最短流程测通：

- `model`: `Nano Banana Pro` 或 `Nano Banana 2`
- `prompt`: 先写简单、直接的描述
- `size`: 先用常规尺寸，例如 `1024x1024`

### 3. 图生图 / 改图流程

```text
[Load Image] -> [LTG Image Chat]
                   ^
          [LTG API Config]
```

或者：

```text
[Load Image] -> [LTG Image Generate(reference_image)]
                   ^
          [LTG API Config]
```

如果你更习惯“像聊天一样下指令”，用 `LTG Image Chat` 会更自然；如果你更想贴近传统图像生成接口，`LTG Image Generate` 会更直接。

### 4. Midjourney 流程

```text
[LTG API Config] -> [LTG MJ Imagine] -> [LTG MJ Action] -> [Preview Image]
```

常见用法是：

- 先 `Imagine`
- 拿到 `task_id`
- 再用 `Action` 做放大、变体或重抽

如果你只想看任务是否完成，也可以把 `task_id` 单独交给 `LTG MJ Query`。

## 主要参数说明

### `LTG Image Generate`

- `prompt`: 图像描述
- `model`: 内置模型下拉
- `custom_model`: 手动覆盖模型名
- `size`: 图片尺寸
- `n`: 生成数量
- `quality`: 画质选项
- `negative_prompt`: 负面提示词
- `reference_image`: 参考图，用于编辑

### `LTG Image Chat`

- `prompt`: 自然语言描述
- `model`: 内置模型下拉
- `custom_model`: 手动覆盖模型名
- `input_image`: 输入图
- `system_prompt`: 系统提示词
- `temperature`: 采样温度
- `max_tokens`: 输出上限

### `LTG MJ Imagine`

- `prompt`: Midjourney 提示词
- `base_images`: 垫图或 Blend 输入图
- `max_wait`: 最大等待秒数
- `poll_interval`: 轮询间隔
- `notify_hook`: 可选回调地址

### `LTG MJ Action`

- `task_id`: 原任务 ID
- `action`: 预置操作
- `custom_id`: 自定义动作 ID
- `max_wait`: 最大等待秒数
- `poll_interval`: 轮询间隔

## 返回值说明

不同节点会返回不同组合，但整体上你可以拿到这些信息：

- `IMAGE`: 生成后的图片张量
- `image_urls`: 图片直链
- `text_response`: 文本响应
- `task_id`: Midjourney 任务 ID
- `cost_info`: 简单费用信息

这让它比较适合继续串接保存、预览、日志记录或者后续处理节点。

## 常见问题

### 1. 为什么我只看到 Nano Banana 的下拉选项？

因为当前版本把“默认下拉模型”做得比较克制，先保证最常用的通路稳定。更多模型可以先通过 `custom_model` 填写模型名调用。

### 2. 为什么配置节点里没有 Base URL？

因为当前代码里已经把 `Base URL` 固定成 `https://api.sydney-ai.com`，目的是减少重复配置。如果你后面希望改成可自定义，也可以很容易再放出来。

### 3. Midjourney 为什么感觉更慢？

因为 MJ 本身就是异步任务模式，不是普通同步图像接口。插件内部会自动轮询，所以等待时间会比普通文生图长一些，这是正常现象。

### 4. 图片没出来怎么办？

可以优先检查这几件事：

- API Key 是否有效
- 中转站当前是否正常
- `custom_model` 是否拼写正确
- Midjourney 任务是否还在排队

## 适合谁用

这个项目比较适合下面几类用户：

- 已经在用 ComfyUI，希望把在线图像模型也接进工作流的人
- 手上有中转 API，希望减少重复操作的人
- 想把 Midjourney 任务、查询、二次操作串起来的人
- 不想为了一个简单接口接入写太多脚本的人

## 后续可扩展方向

如果后面继续维护，这个项目还很适合往这些方向扩：

- 增加更多内置模型下拉
- 把 Base URL 重新开放成可选配置
- 增加更细的错误提示和状态展示
- 补工作流示例图
- 增加费用统计或日志记录能力

## License

MIT
