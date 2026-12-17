-- ========================================
-- 美食教程数据库 Schema
-- 适用于 Supabase (PostgreSQL)
-- ========================================

-- 扩展：用于生成 UUID
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ----------------------------------------
-- 1. 菜谱主表
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS recipes (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipe_no       TEXT UNIQUE,                      -- 人工编号，如 FT-0001
    title           TEXT NOT NULL,                    -- 菜名
    subtitle        TEXT,                             -- 副标题/同款说明
    video_url       TEXT,                             -- 原视频链接
    source_platform TEXT,                             -- 来源平台：bilibili/douyin/youtube/...
    source_author   TEXT,                             -- 原作者
    cover_image     TEXT,                             -- 封面图 URL
    duration_min    INTEGER,                          -- 耗时（分钟）
    difficulty      TEXT,                             -- 难度：简单/中等/困难
    serving_size    TEXT,                             -- 份量，如 "1个（2人分食）"
    category        TEXT,                             -- 品类，如 "西式简餐/三明治"
    steps           TEXT[],                           -- 步骤数组
    tips            TEXT[],                           -- 避坑/注意事项数组
    cooking_methods TEXT[],                           -- 做法：烤/煎/炖/...
    scenes          TEXT[],                           -- 场景：早餐/午餐/晚餐/...
    status          TEXT DEFAULT 'active',            -- active / archived / draft
    extracted_at    TIMESTAMPTZ DEFAULT NOW(),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE recipes IS '菜谱主表';
COMMENT ON COLUMN recipes.recipe_no IS '人工可读编号，如 FT-0001';
COMMENT ON COLUMN recipes.cooking_methods IS '做法标签数组：烤、煎、炖、蒸、煮、炒、炸、凉拌等';
COMMENT ON COLUMN recipes.scenes IS '场景标签数组：早餐、午餐、晚餐、下午茶、夜宵、便当、儿童加餐、待客、节日';
COMMENT ON COLUMN recipes.steps IS '制作步骤，按顺序存储';
COMMENT ON COLUMN recipes.tips IS '避坑/小贴士';

-- ----------------------------------------
-- 2. 食材维度表
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS ingredients (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name        TEXT UNIQUE NOT NULL,                 -- 食材名称
    category    TEXT,                                 -- 类别：主食/肉类/蔬菜/调料/乳制品等
    alias       TEXT[],                               -- 别名
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE ingredients IS '食材维度表';

-- ----------------------------------------
-- 3. 菜谱-食材关联表
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS recipe_ingredients (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipe_id     UUID NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    ingredient_id UUID NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    quantity      TEXT,                               -- 用量，如 "2片"
    note          TEXT,                               -- 备注，如 "马苏里拉"
    UNIQUE (recipe_id, ingredient_id, quantity, note)
);

COMMENT ON TABLE recipe_ingredients IS '菜谱与食材的用量关联';

-- ----------------------------------------
-- 4. 标签维度表（做法/场景/难度/耗时/品类/自定义）
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS tags (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name        TEXT NOT NULL,                        -- 标签名
    tag_type    TEXT NOT NULL,                        -- method/scene/difficulty/time/category/custom
    sort_order  INTEGER DEFAULT 0,
    UNIQUE (name, tag_type)
);

COMMENT ON TABLE tags IS '标签维度表';

-- ----------------------------------------
-- 5. 菜谱-标签关联表
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS recipe_tags (
    id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipe_id UUID NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    tag_id    UUID NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    UNIQUE (recipe_id, tag_id)
);

COMMENT ON TABLE recipe_tags IS '菜谱与标签的多对多关联';

-- ----------------------------------------
-- 6. 视频处理任务记录表
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS extraction_tasks (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    video_url     TEXT NOT NULL,
    status        TEXT DEFAULT 'pending',             -- pending/running/success/failed
    recipe_id     UUID REFERENCES recipes(id) ON DELETE SET NULL,
    raw_text      TEXT,                               -- 原始字幕/转录文本
    error_message TEXT,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE extraction_tasks IS '视频信息提取任务记录';

-- ----------------------------------------
-- 7. 初始化常用标签
-- ----------------------------------------
INSERT INTO tags (name, tag_type, sort_order) VALUES
('烤', 'method', 1),
('煎', 'method', 2),
('炖', 'method', 3),
('蒸', 'method', 4),
('煮', 'method', 5),
('炒', 'method', 6),
('炸', 'method', 7),
('凉拌', 'method', 8),
('空气炸锅', 'method', 9),
('早餐', 'scene', 1),
('午餐', 'scene', 2),
('晚餐', 'scene', 3),
('下午茶', 'scene', 4),
('夜宵', 'scene', 5),
('便当', 'scene', 6),
('儿童加餐', 'scene', 7),
('待客', 'scene', 8),
('节日', 'scene', 9),
('简单', 'difficulty', 1),
('中等', 'difficulty', 2),
('困难', 'difficulty', 3),
('≤15分钟', 'time', 1),
('≤20分钟', 'time', 2),
('≤30分钟', 'time', 3),
('≤45分钟', 'time', 4),
('≤1小时', 'time', 5)
ON CONFLICT (name, tag_type) DO NOTHING;

-- ----------------------------------------
-- 8. 全文搜索支持
-- ----------------------------------------
-- 为菜名建立 GIN 索引，便于关键词搜索
CREATE INDEX IF NOT EXISTS idx_recipes_title ON recipes USING gin(to_tsvector('simple', title));

-- 数组字段 GIN 索引，加速标签筛选
CREATE INDEX IF NOT EXISTS idx_recipes_methods ON recipes USING gin(cooking_methods);
CREATE INDEX IF NOT EXISTS idx_recipes_scenes ON recipes USING gin(scenes);

-- 更新时间触发器
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_recipes_updated_at
    BEFORE UPDATE ON recipes
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_extraction_tasks_updated_at
    BEFORE UPDATE ON extraction_tasks
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ----------------------------------------
-- 9. Row Level Security (RLS) 策略
-- ----------------------------------------
ALTER TABLE recipes ENABLE ROW LEVEL SECURITY;
ALTER TABLE ingredients ENABLE ROW LEVEL SECURITY;
ALTER TABLE recipe_ingredients ENABLE ROW LEVEL SECURITY;
ALTER TABLE tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE recipe_tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE extraction_tasks ENABLE ROW LEVEL SECURITY;

-- 匿名用户可读
CREATE POLICY "Allow public read recipes"
    ON recipes FOR SELECT TO anon USING (status = 'active');

CREATE POLICY "Allow public read ingredients"
    ON ingredients FOR SELECT TO anon USING (true);

CREATE POLICY "Allow public read recipe_ingredients"
    ON recipe_ingredients FOR SELECT TO anon USING (true);

CREATE POLICY "Allow public read tags"
    ON tags FOR SELECT TO anon USING (true);

CREATE POLICY "Allow public read recipe_tags"
    ON recipe_tags FOR SELECT TO anon USING (true);

-- service_role 可读写（后端提取脚本使用）
CREATE POLICY "Allow service role full access recipes"
    ON recipes FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "Allow service role full access ingredients"
    ON ingredients FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "Allow service role full access recipe_ingredients"
    ON recipe_ingredients FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "Allow service role full access tags"
    ON tags FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "Allow service role full access recipe_tags"
    ON recipe_tags FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE POLICY "Allow service role full access extraction_tasks"
    ON extraction_tasks FOR ALL TO service_role USING (true) WITH CHECK (true);

-- ----------------------------------------
-- 10. 表权限授予（GRANT）
-- ----------------------------------------
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO service_role;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO service_role;

-- 确保后续新建的表也自动授权
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO anon;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT ALL PRIVILEGES ON TABLES TO service_role;
