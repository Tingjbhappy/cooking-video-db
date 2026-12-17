// Supabase 配置（请替换为你的项目信息）
const SUPABASE_URL = 'https://zlavtwiuqabagzlzubuy.supabase.co';
const SUPABASE_ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InpsYXZ0d2l1cWFiYWd6bHp1YnV5Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTc0OTY3MTUsImV4cCI6MjExMzA3MjcxNX0.rvXMSSB_kDKNDUJccCxegusRHv0t0dQzePQKyJ4Wqcc';

const supabaseClient = supabase.createClient(SUPABASE_URL, SUPABASE_ANON_KEY);

const filters = {
  methods: ['烤', '煎', '炖', '蒸', '煮', '炒', '炸', '凉拌', '空气炸锅'],
  scenes: ['早餐', '午餐', '晚餐', '下午茶', '夜宵', '便当', '儿童加餐', '待客', '节日'],
  difficulties: ['简单', '中等', '困难'],
  times: [
    { label: '≤15分钟', value: 15 },
    { label: '≤20分钟', value: 20 },
    { label: '≤30分钟', value: 30 },
  ],
};

let selectedMethods = new Set();
let selectedScenes = new Set();
let selectedDifficulty = null;
let selectedMaxTime = null;

function initFilterChips(containerId, items, type) {
  const container = document.getElementById(containerId);
  items.forEach(item => {
    const label = typeof item === 'string' ? item : item.label;
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = label;
    chip.dataset.value = type === 'time' ? item.value : label;
    chip.addEventListener('click', () => toggleFilter(type, chip));
    container.appendChild(chip);
  });
}

function toggleFilter(type, chip) {
  const value = type === 'time' ? parseInt(chip.dataset.value, 10) : chip.dataset.value;

  if (type === 'method') {
    if (selectedMethods.has(value)) {
      selectedMethods.delete(value);
      chip.classList.remove('active');
    } else {
      selectedMethods.add(value);
      chip.classList.add('active');
    }
  } else if (type === 'scene') {
    if (selectedScenes.has(value)) {
      selectedScenes.delete(value);
      chip.classList.remove('active');
    } else {
      selectedScenes.add(value);
      chip.classList.add('active');
    }
  } else if (type === 'difficulty') {
    const container = document.getElementById('difficultyFilters');
    Array.from(container.children).forEach(c => c.classList.remove('active'));
    if (selectedDifficulty === value) {
      selectedDifficulty = null;
    } else {
      selectedDifficulty = value;
      chip.classList.add('active');
    }
  } else if (type === 'time') {
    const container = document.getElementById('timeFilters');
    Array.from(container.children).forEach(c => c.classList.remove('active'));
    if (selectedMaxTime === value) {
      selectedMaxTime = null;
    } else {
      selectedMaxTime = value;
      chip.classList.add('active');
    }
  }

  loadRecipes();
}

function resetFilters() {
  document.getElementById('keyword').value = '';
  selectedMethods.clear();
  selectedScenes.clear();
  selectedDifficulty = null;
  selectedMaxTime = null;
  document.querySelectorAll('.chip.active').forEach(c => c.classList.remove('active'));
  loadRecipes();
}

async function loadRecipes() {
  const resultsEl = document.getElementById('results');
  resultsEl.innerHTML = '<div class="empty-state">加载中...</div>';

  let query = supabaseClient
    .from('recipes')
    .select('*')
    .eq('status', 'active')
    .order('created_at', { ascending: false })
    .limit(50);

  const keyword = document.getElementById('keyword').value.trim();
  if (keyword) {
    query = query.ilike('title', `%${keyword}%`);
  }

  if (selectedMethods.size > 0) {
    query = query.contains('cooking_methods', Array.from(selectedMethods));
  }
  if (selectedScenes.size > 0) {
    query = query.contains('scenes', Array.from(selectedScenes));
  }
  if (selectedDifficulty) {
    query = query.eq('difficulty', selectedDifficulty);
  }
  if (selectedMaxTime) {
    query = query.lte('duration_min', selectedMaxTime);
  }

  const { data, error } = await query;

  if (error) {
    resultsEl.innerHTML = `<div class="empty-state">查询出错：${error.message}</div>`;
    return;
  }

  document.getElementById('totalCount').textContent = data.length;

  if (!data || data.length === 0) {
    resultsEl.innerHTML = '<div class="empty-state">没有找到匹配的菜谱</div>';
    return;
  }

  resultsEl.innerHTML = data.map(recipe => renderRecipeCard(recipe)).join('');
}

function renderRecipeCard(recipe) {
  const tags = [];
  (recipe.cooking_methods || []).forEach(m => tags.push(`<span class="tag method">${m}</span>`));
  if (recipe.duration_min) tags.push(`<span class="tag">${recipe.duration_min} 分钟</span>`);
  if (recipe.difficulty) tags.push(`<span class="tag">${recipe.difficulty}</span>`);
  if (recipe.serving_size) tags.push(`<span class="tag">${recipe.serving_size}</span>`);
  (recipe.scenes || []).slice(0, 2).forEach(s => tags.push(`<span class="tag">适合${s}</span>`));

  const steps = (recipe.steps || []).slice(0, 5).map((s, i) => `<li>${s}</li>`).join('');
  const tips = (recipe.tips || []).slice(0, 3).map(t => `<li>${t}</li>`).join('');
  const ingredients = (recipe.ingredients || [])
    .slice(0, 12)
    .map(i => `<span class="ingredient">${i}</span>`)
    .join('');

  return `
    <article class="recipe-card">
      <h2>${recipe.title}${recipe.subtitle ? ` <small style="color:#888">(${recipe.subtitle})</small>` : ''}</h2>
      <div class="recipe-tags">${tags.join('')}</div>
      <div class="recipe-info">
        <span><strong>场景：</strong>${(recipe.scenes || []).join(' / ') || '-'}</span>
        <span><strong>品类：</strong>${recipe.category || '-'}</span>
      </div>
      <div class="recipe-section">
        <strong>步骤：</strong>
        <ol>${steps}${(recipe.steps || []).length > 5 ? '<li>...</li>' : ''}</ol>
      </div>
      ${tips ? `<div class="recipe-section"><strong>避坑：</strong><ul>${tips}</ul></div>` : ''}
      ${ingredients ? `<div class="recipe-section"><strong>食材：</strong><div class="ingredient-list">${ingredients}</div></div>` : ''}
      <div class="recipe-footer">
        <span>${recipe.recipe_no || ''} · ${recipe.created_at ? recipe.created_at.split('T')[0] : ''}</span>
        ${recipe.video_url ? `<a href="${recipe.video_url}" target="_blank" rel="noopener">打开教程 →</a>` : ''}
      </div>
    </article>
  `;
}

// 初始化
document.addEventListener('DOMContentLoaded', () => {
  initFilterChips('methodFilters', filters.methods, 'method');
  initFilterChips('sceneFilters', filters.scenes, 'scene');
  initFilterChips('difficultyFilters', filters.difficulties, 'difficulty');
  initFilterChips('timeFilters', filters.times, 'time');

  document.getElementById('resetBtn').addEventListener('click', resetFilters);
  document.getElementById('keyword').addEventListener('input', debounce(loadRecipes, 300));

  loadRecipes();
});

function debounce(fn, wait) {
  let timer = null;
  return function (...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), wait);
  };
}
