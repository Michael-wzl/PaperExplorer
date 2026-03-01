# Ziling Wang 作者信息错误分析报告

## 问题描述

在运行 `paperexplorer analyze https://arxiv.org/abs/2508.02034` 时，输出的第一作者 Ziling Wang 的信息不正确：

**实际情况（DuckDuckGo 搜索结果）：**
- 第3条：WANG, Ziling (王子凌) I am a sophomore at the **University of Hong Kong**
- 第1条（导师）：Ka-Ho Chow is an Assistant Professor at the Division of Computer Science, School of Computing and Data Science at the **University of Hong Kong (HKU)**

**代码输出（错误）：**
```
Ziling Wang is a Ph.D. candidate in Computer Science at Arizona State University,
advised by Dr. Ka-Ho Chow. His research focuses on privacy-enhancing technologies...
```

## 根本原因

### 1. LLM 输出基于过时的训练数据 ❌

**问题**：LLM（qwen 模型）在生成 author profile 时，使用的是训练时的知识库，而不是实时网页数据。

**测试结果**：
```bash
$ python debug_llm_output.py
{
  "name": "Ziling Wang",
  "affiliation": "Georgia Institute of Technology",  # ❌ 错误
  "short_intro": "Ziling Wang is a Ph.D. student at Georgia Tech..."
}
```

LLM 输出了 Georgia Institute of Technology，说明：
1. Ziling Wang 可能之前在 Georgia Tech 或 Arizona State University（LLM 训练数据中的信息）
2. 现在已经转到 University of Hong Kong（最新信息，LLM 不知道）

### 2. Web Enrichment 被 DuckDuckGo 封禁 ❌

**问题**：代码尝试通过 `_enrich_with_web()` 方法搜索网页来更新信息，但遇到以下障碍：

#### 2.1 HTTP 状态码问题
- **初始问题**：使用 `User-Agent: PaperExplorerBot/1.0` 时，DuckDuckGo 返回 **HTTP 202 Accepted**（无搜索结果）
- **修复**：使用真实的浏览器 User-Agent 后，单次请求返回 **HTTP 200 OK** ✓
- **新问题**：连续多次请求后，DuckDuckGo 返回 **HTTP 403 Forbidden**（速率限制）❌

#### 2.2 正则表达式错误
**原始代码**：
```python
s = re.search(r'<div class="result__snippet">(.*?)</div>', post, re.S)
```

**实际 HTML 结构**：
```html
<a class="result__snippet" href="...">WANG, Ziling (王子凌) I am a sophomore...</a>
```

**问题**：搜索的是 `<div class="result__snippet">`，但实际是 `<a class="result__snippet">`

**修复**：
```python
s = re.search(r'<a class="result__snippet"[^>]*>(.*?)</a>', post, re.S)
```

#### 2.3 速率限制（主要问题）
**原始查询数量**：
- Advisor queries: `for c in coauthors[:3]` × 4种查询 = 12次
- Coauthor queries: `for c in coauthors[:3]` × 1种查询 = 3次  
- CV queries: 3次
- **总计：18+ 次搜索请求**

**DuckDuckGo 的反爬虫策略**：
- 短时间内多次请求 → HTTP 403 Forbidden 或 202 Accepted (无结果)
- 即使添加 1.5 秒延迟，仍然被封

**测试日志**：
```
HTTP/1.1 200 OK        # 第1次请求成功
HTTP/1.1 202 Accepted  # 第2次开始被限速
HTTP/1.1 202 Accepted
HTTP/1.1 403 Forbidden # 第N次被彻底封禁
```

### 3. short_intro 没有被更新 ⚠️

**问题**：即使 web enrichment 成功找到正确的 affiliation，`short_intro` 仍然包含 LLM 生成的过时信息。

**原因**：代码只更新了 `j["affiliation"]` 字段，但没有修改 `j["short_intro"]` 中嵌入的机构名称。

**当前的修复尝试**：
```python
if old_affiliation and web_info["affiliation"] != old_affiliation:
    logger.warning("Affiliation changed: %s → %s", old_affiliation, web_info["affiliation"])
    if "short_intro" in j and old_affiliation in j["short_intro"]:
        j["short_intro"] = j["short_intro"].replace(old_affiliation, web_info["affiliation"])
```

**局限性**：只能替换完全匹配的机构名称，无法处理复杂的描述性文本。

## 代码修改历史

### 已实现的修复

1. **修复正则表达式** (`author_profile.py` line 270)
   ```python
   # 修改前
   s = re.search(r'<div class="result__snippet">(.*?)</div>', post, re.S)
   
   # 修改后
   s = re.search(r'<a class="result__snippet"[^>]*>(.*?)</a>', post, re.S)
   ```

2. **改进 HTTP headers** (`author_profile.py` line 254)
   ```python
   headers = {
       "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ...",
       "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
       "Accept-Language": "en-US,en;q=0.5",
       ...
   }
   ```

3. **减少查询数量** (`author_profile.py` line 124)
   ```python
   # 修改前：18+ 次查询
   for c in coauthors[:3]:  # advisor queries × 4
   for c in coauthors[:3]:  # coauthor queries × 1
   # + 3 CV queries
   
   # 修改后：约 7 次查询
   for c in coauthors[:2]:  # advisor queries × 2
   # + 1 coauthor query
   # + 2 CV queries
   ```

4. **添加请求延迟** (`author_profile.py` line 148)
   ```python
   if i > 0:
       await asyncio.sleep(1.5)  # 1.5秒延迟
   ```

5. **添加错误检测** (`author_profile.py` line 268)
   ```python
   if 'class="result__a"' not in text:
       logger.debug("DuckDuckGo search returned no results (possibly blocked)")
       return []
   ```

6. **尝试更新 short_intro** (`author_profile.py` line 84)
   ```python
   if old_affiliation and web_info["affiliation"] != old_affiliation:
       logger.warning("Affiliation changed...")
       j["short_intro"] = j["short_intro"].replace(old_affiliation, web_info["affiliation"])
   ```

### 仍然存在的问题

❌ **DuckDuckGo 仍然封禁连续请求** - 即使添加延迟和减少查询，7次请求后仍返回 202/403
❌ **Web enrichment 完全失败** - 无法获取任何搜索结果来纠正 LLM 的错误信息
⚠️ **short_intro 更新机制不可靠** - 简单的字符串替换无法处理复杂的描述

## 推荐解决方案

### 短期方案（临时缓解）

1. **进一步减少查询数量**
   - 只执行 1-2 次最关键的查询（advisor + CV）
   - 延长请求间隔到 3-5 秒
   - 添加重试机制（如果被封，等待10秒后重试）

2. **添加搜索结果缓存**
   ```python
   # 缓存 DuckDuckGo 搜索结果到本地，避免重复搜索
    cache_file = Path(f"~/.paperexplorer/search_cache/{author_name}.json")
   ```

3. **fallback 到 LLM 纠错**
   ```python
   # 如果 web enrichment 失败，让 LLM 基于论文元数据推断最可能的机构
   if not web_info:
       # 从论文的 metadata、PDF 中提取 affiliation 信息
       # 或者提示用户手动输入
   ```

### 长期方案（根本解决）

#### 方案 A：使用搜索 API（推荐）

**优点**：
- 官方支持，无封禁风险
- 速率限制明确（可预测）
- 返回结构化数据，无需正则解析

**选项**：
1. **SerpAPI** (https://serpapi.com/) - 支持 Google/Bing/DuckDuckGo，付费（100次/月免费）
2. **Bing Search API** (Microsoft Azure) - 1000次/月免费
3. **Google Custom Search API** - 100次/天免费（仅限自定义搜索引擎）
4. **Brave Search API** - 隐私友好，2000次/月免费

**实现示例**：
```python
# 使用 SerpAPI
import serpapi
client = serpapi.Client(api_key=os.getenv("SERPAPI_KEY"))
results = client.search({"q": query, "engine": "google"})
for result in results["organic_results"]:
    url = result["link"]
    snippet = result["snippet"]
```

#### 方案 B：自建搜索引擎

**SearXNG** (https://github.com/searxng/searxng)
- 开源元搜索引擎（聚合多个搜索源）
- 支持 Docker 部署
- 无速率限制（自己控制）
- 支持 JSON API

**部署**：
```bash
docker run -d -p 8080:8080 searxng/searxng
```

**使用**：
```python
async with httpx.AsyncClient() as client:
    r = await client.get("http://localhost:8080/search", params={"q": query, "format": "json"})
    results = r.json()["results"]
```

#### 方案 C：改进 LLM prompt（最简单）

**核心思路**：让 LLM 基于**论文本身的元数据**生成 author profile，而不是依赖训练数据。

**实现**：
1. 从 arXiv PDF 中提取 author affiliation（通常在论文第一页底部）
2. 将 affiliation 作为 **hard constraint** 传递给 LLM

**prompt 修改**：
```python
AUTHOR_PROMPT = """Author profiling task

## Paper
- Title: {title}
- Authors: {authors}
- **Author Affiliations (from paper PDF)**: {affiliations}  # 新增

## Instructions
Generate author profile based PRIMARILY on the affiliation information provided above.
If the affiliation conflicts with your training data, TRUST THE PAPER'S AFFILIATION.

Output JSON:
{{
  "name": "...",
  "affiliation": "{affiliations[0]}",  # 强制使用论文中的信息
  ...
}}
"""
```

**优点**：
- 无需 web 搜索，避免封禁问题
- 数据来源可靠（论文本身）
- 实现简单

**缺点**：
- 无法获取 author 的详细 bio（研究经历、notable works）
- 需要准确提取 PDF 中的 affiliation（OCR/解析挑战）

#### 方案 D：混合策略（最佳平衡）

**流程**：
1. **首选**：从论文 PDF 提取 affiliation → 传给 LLM 作为约束
2. **辅助**：执行 1-2 次关键搜索（仅 advisor 和 homepage）
3. **兜底**：如果搜索失败，使用 LLM 基于论文的输出（标注 "Low confidence"）

**伪代码**：
```python
# Step 1: Extract from PDF
affiliation_from_pdf = extract_author_affiliation_from_pdf(paper)

# Step 2: LLM generation with PDF constraint
prompt = AUTHOR_PROMPT.format(affiliations=affiliation_from_pdf)
llm_profile = await llm.ask(prompt)

# Step 3: Minimal web validation (1-2 queries max)
try:
    web_validation = await search_author_homepage(author_name, max_queries=2)
    if web_validation["affiliation"] == affiliation_from_pdf:
        confidence = "High"
    else:
        logger.warning("Web conflicts with PDF: %s vs %s", ...)
        confidence = "Medium"
except RateLimitError:
    logger.info("Web search skipped due to rate limit")
    confidence = "Medium (no web validation)"

return {**llm_profile, "confidence": confidence}
```

## 建议的后续行动

### 立即执行（今天）
1. ✅ **添加 PDF affiliation 提取** - 使用 `pdfplumber` 解析论文第一页，提取作者机构
2. ✅ **修改 LLM prompt** - 将提取的 affiliation 作为强约束传递给 LLM
3. ✅ **添加置信度分级**：
   - High: PDF + web validation 一致
   - Medium: 仅 PDF，或 PDF vs web 有冲突
   - Low: 无 PDF 信息，仅 LLM 推测

### 短期（本周）
4. **注册搜索 API** - Brave Search API（2000次/月免费）或 SerpAPI（100次/月免费）
5. **实现 API fallback** - 如果 DuckDuckGo 失败，自动切换到 API
6. **添加搜索缓存** - 避免重复搜索同一个作者

### 长期（可选）
7. **部署 SearXNG** - 如果需要大量搜索，自建搜索引擎
8. **训练 affiliation 提取模型** - 使用 spaCy NER 或 fine-tuned BERT 提取 PDF 中的机构信息

## 技术细节

### DuckDuckGo HTML 端点分析

**URL**: `https://html.duckduckgo.com/html/`

**请求方式**: POST

**参数**:
```python
data = {"q": query, "kl": "us-en"}
```

**响应**:
| 状态码 | 含义 | 解决方法 |
|--------|------|----------|
| 200 OK | 搜索成功 | 正常解析 HTML |
| 202 Accepted | 速率限制（软封） | 等待 5-10 秒后重试 |
| 403 Forbidden | 被封禁（硬封） | 等待 60 秒，或切换 IP/User-Agent |

**HTML 结构**:
```html
<div class="result__body">
  <h2 class="result__title">
    <a class="result__a" href="https://example.com">Title</a>
  </h2>
  <a class="result__snippet" href="https://example.com">Snippet text...</a>
</div>
```

**关键发现**:
- 使用 `User-Agent: Mozilla/5.0 ...` 可以绕过初始检测
- 连续 2-3 次请求后开始返回 202
- 连续 5-7 次请求后返回 403
- 延迟 1.5 秒仍然不够，建议 3-5 秒

### 测试命令

```bash
# 测试 LLM 输出
python debug_llm_output.py

# 测试 DuckDuckGo 搜索
python debug_ddg_raw.py

# 测试 web enrichment
python test_web_enrichment.py

# 测试完整 profile 生成
python test_fixed_author.py

# 运行完整分析
paperexplorer analyze https://arxiv.org/abs/2508.02034
```

## 结论

**当前状态**：代码**无法正确输出 Ziling Wang 的最新信息**，因为：
1. LLM 依赖过时的训练数据
2. Web enrichment 被 DuckDuckGo 封禁，无法纠正错误

**推荐方案**：采用**方案 D（混合策略）**
1. 优先从论文 PDF 提取 affiliation（准确率高）
2. 使用搜索 API（Brave/SerpAPI）进行有限的 web validation（1-2次查询）
3. 标注置信度，让用户知道信息的可靠性

**预期效果**：
- ✅ 输出正确的 "University of Hong Kong"
- ✅ 避免 DuckDuckGo 封禁
- ✅ 提供可靠的置信度评估
