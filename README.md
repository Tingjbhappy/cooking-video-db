# 🍳 美食教程视频数据库

从做菜教程视频中自动提取结构化信息，构建可检索的美食数据库。使用 **Supabase** 存储数据，**OpenAI** 提取视频内容，前端提供与截图一致的检索页。

---

## ✨ 功能

- **视频信息提取**：支持 B站、抖音、YouTube、小红书等主流平台。
- **多模态处理**：优先使用平台字幕，无字幕时自动下载音频并用 Whisper 转录。
- **LLM 结构化抽取**：自动提取菜名、做法、场景、食材、步骤、避坑、耗时、难度、品类等。
- **Supabase 数据库**：完整的数据库 Schema，支持食材、标签、任务记录。
- **前端检索页**：按关键词、做法、场景、难度、耗时筛选，结果卡片展示。
- **批量导入**：支持从 JSON/CSV/TXT 批量导入视频 URL。

---

## 📁 项目结构

```
cooking-video-db/
├── config/
│   └── schema.sql              # Supabase 数据库建表脚本
├── src/
│   ├── config.py               # 环境变量与路径配置
│   ├── video_processor.py      # 视频下载、字幕提取、Whisper 转录
│   ├── llm_extractor.py        # OpenAI LLM 结构化信息抽取
│   ├── supabase_client.py      # Supabase 数据库操作封装
│   └── pipeline.py             # 完整提取流程编排
├── scripts/
│   ├── run_extraction.py       # 单视频提取入口
│   └── batch_import.py         # 批量导入入口
├── frontend/
│   ├── index.html              # 检索页
│   ├── styles.css              # 样式
│   └── app.js                  # Supabase 查询与渲染
├── tests/                      # 测试
├── data/                       # 临时音视频、字幕文件
├── .env.example                # 环境变量示例
├── requirements.txt
└── README.md
```

---

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone <你的 GitHub 仓库地址>.git
cd cooking-video-db
```

### 2. 安装依赖

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

> 需要安装 FFmpeg，yt-dlp 和 Whisper 依赖它处理音视频。

### 3. 配置环境变量

复制 `.env.example` 为 `.env`，并填入你的真实配置：

```bash
cp .env.example .env
```

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key

OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

> 后端脚本请使用 **service_role key**，因为需要写入数据。前端页面使用 **anon key**。

### 4. 初始化 Supabase 数据库

在 Supabase SQL Editor 中执行 `config/schema.sql`，创建所有表、索引、触发器和 RLS 策略。

### 5. 提取单个视频

```bash
python scripts/run_extraction.py "https://www.bilibili.com/video/BVxxxxx"
```

### 6. 批量导入

准备一个 `urls.txt`，每行一个视频 URL：

```text
https://www.bilibili.com/video/BV1aa
https://www.douyin.com/video/xxxx
```

然后执行：

```bash
python scripts/batch_import.py urls.txt
```

也支持 JSON/CSV 格式，详见 `scripts/batch_import.py`。

### 7. 打开前端检索页

用浏览器直接打开 `frontend/index.html`，或在本地启动静态服务器：

```bash
cd frontend
python -m http.server 8080
```

然后在浏览器访问 `http://localhost:8080`。

> 修改 `frontend/app.js` 顶部的 `SUPABASE_URL` 和 `SUPABASE_ANON_KEY` 为你自己的项目信息。

---

## 🗄️ 数据库设计

核心表：

| 表名 | 说明 |
|------|------|
| `recipes` | 菜谱主表，包含标题、做法、场景、步骤、避坑等 |
| `ingredients` | 食材维度表 |
| `recipe_ingredients` | 菜谱与食材用量关联 |
| `tags` | 标签维度表（做法/场景/难度/耗时/品类/自定义） |
| `recipe_tags` | 菜谱与标签关联 |
| `extraction_tasks` | 视频提取任务记录 |

截图中的字段已映射到 `recipes` 表：

- 菜名 → `title`
- 副标题 → `subtitle`
- 做法 → `cooking_methods`（数组）
- 场景 → `scenes`（数组）
- 难度 → `difficulty`
- 耗时 → `duration_min`
- 份量 → `serving_size`
- 品类 → `category`
- 步骤 → `steps`（数组）
- 避坑 → `tips`（数组）
- 食材 → 通过 `recipe_ingredients` 关联
- 编号 → `recipe_no`

---

## 🔧 自定义与扩展

### 替换 LLM 服务商

修改 `src/llm_extractor.py` 中的 `OpenAI` 客户端初始化参数即可兼容任何 OpenAI 格式 API。

### 调整提示词

编辑 `src/llm_extractor.py` 中的 `EXTRACTION_PROMPT`，可以：

- 增加新的字段（如热量、营养成分）
- 限制输出语言
- 要求更详细的步骤拆分

### 部署前端

- GitHub Pages：把 `frontend/` 目录作为静态站点发布。
- Vercel/Netlify：直接拖拽 `frontend/` 目录部署。

---

## ⚠️ 注意事项

1. **版权问题**：本项目仅用于个人学习整理，请勿抓取或传播未经授权的视频内容。
2. **字幕质量**：平台自动字幕可能有误，关键菜谱建议人工复核。
3. **API 费用**：使用 OpenAI API 会产生费用，批量导入前建议先用 1-2 个视频测试。
4. **Whisper 转录**：首次使用会自动下载模型，较大模型需要更多显存/内存。

---

## 🧪 运行测试

```bash
pytest tests/
```

---

## 📄 License

MIT License
