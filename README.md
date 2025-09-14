# DailyArxiv - 学术论文自动追踪与发布系统

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![arXiv](https://img.shields.io/badge/arXiv-API-red)](https://arxiv.org/)

## 📚 项目简介

DailyArxiv 是一个自动化的学术论文追踪与发布系统，专门用于从 arXiv.org 获取最新论文，生成可视化报告，并自动发布到微信公众号。该系统支持按关键词筛选论文、自动翻译摘要、生成词云图等功能，帮助研究人员高效追踪领域最新进展。

## ⚠️ 注意事项

- 🔐 确保 API 密钥安全，不要提交到版本控制系统
- ⚠️ **微信API权限限制**：微信公众号平台已收回个人公众号的自动发布权限，系统只能上传草稿，需手动发布
- ✅ 微信公众号需要已认证才能使用相关 API
- 💰 OpenAI API 调用会产生费用，请注意使用额度
- 🖥️ 建议在服务器上部署以保证定时任务稳定运行
- 📊 每日arXiv更新时间通常在北京时间凌晨，建议21:00后执行采集
- 🗄️ 定期清理 saves 目录中的历史文件以节省存储空间


## ✨ 主要功能

- 🔍 **自动化论文追踪** - 定时从 arXiv.org 获取最新论文
- 🎯 **关键词筛选** - 支持多关键词组合筛选相关论文
- 🌐 **智能翻译** - 集成 ChatGPT API 自动翻译论文标题和摘要
- ☁️ **词云生成** - 自动生成论文标题词云，直观展示研究热点
- 📱 **微信发布** - 自动将整理好的论文列表上传为微信公众号草稿
- ⏰ **定时任务** - 每日定时执行采集（21:00）和草稿上传（08:00）任务

## 🏗️ 系统架构

```
DailyArxiv/
├── main.py              # 主程序入口，定时任务调度
├── cmd.txt              # 命令示例文件
├── requirements.txt     # 项目依赖
├── .gitignore          # Git忽略配置
├── tools/              # 核心功能模块
│   ├── tool.py         # 论文搜索、处理、词云生成
│   ├── paper.py        # 论文对象封装类
│   ├── wechat.py       # 微信公众号API接口
│   ├── constant.py     # 常量配置（关键词、中英文映射）
│   └── private.py      # 私密配置（API密钥）
└── saves/              # 输出文件目录
    └── 年/月/日期/关键词/
        ├── result.md   # Markdown格式论文列表
        └── wordcloud.png # 词云图
```

## 🚀 快速开始

### 环境要求

- Python 3.8+
- Conda（推荐）或 pip

### 安装步骤

1. **克隆项目**
```bash
git clone https://github.com/yourusername/DailyArxiv.git
cd DailyArxiv
```

2. **创建虚拟环境**
```bash
conda create -n arxiv python=3.8
conda activate arxiv
```

3. **安装依赖**
```bash
pip install -r requirements.txt
```

4. **配置API密钥**

创建 `tools/private.py` 文件并添加以下配置：
```python
# OpenAI API密钥（用于翻译）
TOKEN_CHATGPT = "your_openai_api_key"

# 微信公众号配置
APPID_WECHAT = "your_wechat_appid"
SECRET_WECHAT = "your_wechat_secret"

# 其他可选配置
TOKEN_CAIYUN = "your_caiyun_token"  # 彩云翻译API（可选）
```

## 📖 使用方法

### 基础用法

```bash
# 使用默认配置运行（定时任务模式）
python main.py

# 指定关键词搜索
python main.py -k federated recommendation multimodal

# 启用翻译功能
python main.py -t True -k federated recommendation

# 完整参数示例
python main.py -t True -k federated recommendation multimodal agent -s ./saves -m result.md -w wordcloud.png
```

### 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-k, --keywords` | 搜索关键词列表 | `["federated"]` |
| `-t, --translated` | 是否翻译标题和摘要 | `False` |
| `-m, --markdown` | Markdown文件名 | `result.md` |
| `-w, --wordcloud` | 词云图文件名 | `wordcloud.png` |
| `-s, --save_path` | 保存路径 | `./saves` |
| `--max_results` | 最大结果数量 | `1000` |
| `-f, --field` | 论文领域名称 | `领域` |

## ⚙️ 配置说明

### 关键词配置

在 `tools/constant.py` 中配置：

```python
# 词云过滤词列表
REMOVED_WORDS = ['federated', 'learning', 'recommendation', ...]

# 英文关键词到中文的映射
EN_CN = {
    'federated': '联邦学习',
    'recommendation': '推荐系统',
    'multimodal': '多模态',
    'agent': '智能体'
}
```

### 定时任务配置

在 `main.py` 中配置定时任务：

```python
# 每日21:00执行论文采集
schedule.every().day.at("21:00").do(write, cfg=cfg)

# 每日08:00上传草稿到微信公众号
schedule.every().day.at("08:00").do(publish, media_id=cfg.media_id)
```

## 🔧 核心模块说明

### tool.py - 核心业务逻辑
- `search_and_write()` - 主流程控制
- `fetch_arxiv_html()` - 获取arXiv页面
- `extract_arxiv_submissions_from_html()` - 解析论文信息
- `generate_wordcloud()` - 生成词云
- `translator()` - 调用翻译API
- `write_article()` - 生成微信文章格式

### paper.py - 论文数据模型
- `Paper` 类 - 论文数据封装
- 自动翻译集成
- UTF-8编码处理

### wechat.py - 微信接口
- Access Token自动管理
- 图片上传功能
- 草稿创建与发布
- 完整的错误处理

## 📊 输出示例

### 目录结构
```
saves/
└── 2024/
    └── 11/
        └── 2024-11-02/
            ├── federated/
            │   ├── result.md
            │   └── wordcloud.png
            ├── recommendation/
            │   ├── result.md
            │   └── wordcloud.png
            └── multimodal/
                ├── result.md
                └── wordcloud.png
```

### 生成内容
1. **Markdown文件** - 包含论文标题、作者、链接、摘要
2. **词云图** - 基于论文标题的可视化图表
3. **微信文章** - 格式化的HTML内容，包含目录和详细信息

## 🔄 工作流程

```mermaid
graph LR
    A[定时触发] --> B[获取arXiv数据]
    B --> C[关键词筛选]
    C --> D[翻译处理]
    D --> E[生成词云]
    E --> F[创建文章]
    F --> G[上传微信草稿]
```

1. **数据采集** - 从 arXiv.org 获取最新论文列表
2. **内容筛选** - 根据关键词过滤相关论文
3. **翻译处理** - 调用 ChatGPT API 翻译标题和摘要
4. **可视化生成** - 创建词云图展示研究热点
5. **文章格式化** - 生成适合微信公众号的HTML格式
6. **上传草稿** - 上传到微信公众号平台（需手动发布）

## 🔌 API集成

### OpenAI ChatGPT
- 模型：gpt-4o-mini
- 用途：论文标题和摘要翻译
- 特性：支持LaTeX到Markdown转换

### 微信公众号API
- 草稿管理接口
- 图片上传接口
- ~~文章发布接口~~（已被官方收回权限）
- Token自动刷新机制

> ⚠️ **重要说明**：微信公众号平台已于2025年收回个人公众号的自动发布文章API权限，目前系统只能自动上传草稿，需要手动在公众号后台发布文章。

### arXiv API
- 论文搜索接口
- 批量ID查询
- 元数据获取


## 🛠️ 故障排除

### 常见问题

1. **API调用失败**
   - 检查网络连接
   - 验证API密钥是否正确
   - 确认API额度是否充足

2. **翻译功能异常**
   - 检查OpenAI API密钥
   - 确认网络可访问OpenAI服务

3. **微信草稿上传失败**
   - 检查Access Token是否过期
   - 确认AppID和Secret配置正确
   - 验证公众号是否已认证
   - 注意：个人公众号无自动发布权限，只能上传草稿

4. **定时任务不执行**
   - 确保程序持续运行
   - 检查系统时间设置
   - 查看日志文件排查错误

## 📈 性能优化

- 使用缓存机制减少API调用
- 批量处理论文提高效率
- 异步请求优化响应时间
- 自动清理临时文件节省空间

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 提交 Pull Request

### 开发规范

- 遵循 PEP 8 代码风格
- 添加适当的注释和文档
- 编写单元测试（如适用）
- 更新 README 文档

## 📄 开源协议

本项目采用 MIT 协议 - 详见 [LICENSE](LICENSE) 文件

## 📮 联系方式

如有问题或建议，请通过以下方式联系：

- 提交 [Issue](https://github.com/yourusername/DailyArxiv/issues)

## 🙏 致谢

- [arXiv.org](https://arxiv.org/) - 提供论文数据源
- [OpenAI](https://openai.com/) - 提供翻译服务
- [WeChat](https://mp.weixin.qq.com/) - 提供公众号平台
- 所有贡献者和使用者

---


⭐ 如果这个项目对你有帮助，请给个 Star！