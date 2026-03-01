# Google Scholar 集成实现总结

## ✅ 已完成的工作

### 1. Google Scholar 搜索优先级
- **修改 `_enrich_with_web()` 方法**：将 Google Scholar 查询设置为最高优先级
  - Priority 1: `site:scholar.google.com "{author name}"`
  - Priority 2: University homepage/faculty profile
  - Priority 3: Advisor-focused queries (limited)
  - Priority 4: CV search on .edu domains

### 2. Google Scholar Profile 提取器
- **新增 `_extract_scholar_profile()` 方法**：从 Google Scholar 个人主页提取机构信息
  - 支持三种提取模式：
    - Method 1: `<div class="gsc_prf_il">University Name</div>`  (最可靠)
    - Method 2: `<span class="gsc_prf_il">University Name</span>` (备用格式)
    - Method 3: 正则表达式匹配 University/Institute 关键词
  - 返回格式: `{"affiliation": "University of Hong Kong"}`

### 3. 置信度评分增强
- **更新 `_calculate_confidence()` 方法**：新增 `is_scholar_verified` 参数
  - **High**: Google Scholar验证 + PDF确认，或 Scholar单独验证，或 PDF+CV
  - **Medium**: 仅PDF，或PDF和Web不一致
  - **Low**: 无外部证据（仅LLM推断）

- **更新 `_get_confidence_reason()` 方法**：
  - 优先显示 "verified by Google Scholar"
  - 如果 Scholar 和 PDF 都有，显示对比结果
  - 示例: "verified by Google Scholar, matches paper PDF affiliation"
  - 示例: "verified by Google Scholar (Scholar: HKU, PDF: HKU School of Computing)"

### 4. Web搜索流程优化
- 立即返回机制：一旦找到 Google Scholar profile，立即返回结果（跳过其他低优先级搜索）
- 延迟控制：查询之间增加 2 秒延迟以避免触发 rate limiting
- 特殊处理：检测 `scholar.google.com/citations?user=` URL 并调用专门的提取器

### 5. Profile生成流程集成
- PDF affiliation 优先作为基准（来自论文第一页）
- Web enrichment 尝试通过 Google Scholar 验证
- 如果两者匹配：Confidence = High
- 如果两者不同：记录差异，置信度根据源可靠性判断

## ⚠️ 当前限制

### DuckDuckGo 阻止问题
测试日志显示：
```
HTTP/1.1 202 Accepted
DuckDuckGo search returned no results (possibly blocked).
Query: site:scholar.google.com "Ziling Wang"
```

**原因**: DuckDuckGo 检测到自动化请求并返回 HTTP 202 (无内容)

**影响**: Google Scholar 搜索查询被发送，但无法获取结果

## 📋 建议的后续步骤

### 方案 A: 使用 Scholarly Library（推荐）
```bash
pip install scholarly
```

优点:
- 免费，无需 API key
- 直接访问 Google Scholar，不依赖 DuckDuckGo
- 提供结构化数据，无需HTML解析
- 社区维护良好

示例代码:
```python
from scholarly import scholarly

def search_scholar_author(author_name: str) -> dict | None:
    """Search Google Scholar for author profile"""
    search_query = scholarly.search_author(author_name)
    try:
        first_author = next(search_query)
        author_info = scholarly.fill(first_author)
        return {
            "affiliation": author_info.get("affiliation"),
            "email": author_info.get("email"),
            "interests": author_info.get("interests", []),
            "scholar_id": author_info.get("scholar_id")
        }
    except StopIteration:
        return None
```

### 方案 B: 使用 SerpAPI (付费但可靠)
```bash
pip install google-search-results
```

优点:
- 稳定的官方 API
- 100 次免费搜索/月
- 支持多种搜索引擎

价格: $75/月 (5000次搜索)

### 方案 C: 增强反爬虫能力 (临时方案)
- 添加随机 User-Agent 轮换
- 使用代理池
- 增加更长的随机延迟 (5-10秒)
- 使用 Selenium/Playwright 模拟真实浏览器

**不推荐**: 不稳定，可能随时失效

## 🧪 测试验证

### 创建的测试文件
1. `test_affiliation_extraction.py` - 验证PDF提取和基础置信度
2. `test_google_scholar_integration.py` - 验证Google Scholar集成（被DuckDuckGo阻止）

### 当前测试结果
```
📝 Name: Ziling Wang
🏛️  Affiliation: School of Computing and Data Science
📊 Confidence: Medium
💡 Reason: affiliation extracted from paper PDF
```

✅ PDF 提取正常工作
❌ Google Scholar 验证被 DuckDuckGo 阻止

### 期望结果（修复后）
```
📝 Name: Ziling Wang
🏛️  Affiliation: The University of Hong Kong
📊 Confidence: High
💡 Reason: verified by Google Scholar, matches paper PDF affiliation
🔗 Sources:
   1. https://scholar.google.com/citations?user=XXXXX (Google Scholar)
   2. [PDF] paper.pdf
```

## 📄 修改的文件清单

1. **paperexplorer/analysis/author_profile.py** (主要修改)
   - `_enrich_with_web()`: 重构搜索优先级，添加 Scholar 特殊处理
   - `_extract_scholar_profile()`: **新方法** 从 Scholar页面提取机构信息
   - `_calculate_confidence()`: 添加 `is_scholar_verified` 参数
   - `_get_confidence_reason()`: 添加 Scholar 验证信息显示
   - `profile()`: 集成 Scholar 验证逻辑，检测 `source_type == "google_scholar"`

2. **paperexplorer/utils/affiliation_extractor.py** (之前完成)
   - PDF affiliation 提取已正常工作
   - 文本规范化处理 "SchoolofComputing" → "School of Computing"

## 🎯 下一步行动

**立即推荐**: 集成 `scholarly` 库

```bash
# 安装
pip install scholarly

# 在 author_profile.py 中添加
from scholarly import scholarly

async def _search_google_scholar_direct(self, author_name: str) -> dict | None:
    """Direct Google Scholar search using scholarly library"""
    try:
        search_query = scholarly.search_author(author_name)
        first_result = next(search_query, None)
        
        if first_result:
            # Fill in full details
            author_info = scholarly.fill(first_result)
            return {
                "affiliation": author_info.get("affiliation"),
                "source_type": "google_scholar",
                "confidence": "high",
                "scholar_id": author_info.get("scholar_id"),
                "email": author_info.get("email_domain"),
                "sources": [f"https://scholar.google.com/citations?user={author_info.get('scholar_id')}"]
            }
    except Exception as e:
        logger.debug(f"Scholarly search failed: {e}")
    
    return None

# 在 _enrich_with_web() 开头调用
if self.enrich_with_web:
    # Try scholarly first (most reliable)
    scholar_info = await self._search_google_scholar_direct(first)
    if scholar_info:
        return scholar_info
    
    # Fallback to DuckDuckGo search...
```

这样可以完全绕过 DuckDuckGo 阻止问题，直接获取 Google Scholar 官方数据。

## ✨ 功能亮点

1. **PDF为基准**: 论文头部信息作为第一优先级的真实来源
2. **Scholar验证**: Google Scholar 个人主页验证作者当前机构
3. **置信度透明**: 明确标注信息来源和可靠性
4. **差异检测**: 自动发现并报告 PDF 和 Scholar 机构不一致（作者可能换了学校）
5. **优雅降级**: 如果 Scholar 不可用，仍可依赖 PDF 提供 Medium 置信度结果

## 📚 参考链接

- Scholarly Library: https://scholarly.readthedocs.io/
- SerpAPI Google Scholar: https://serpapi.com/google-scholar-api
- Google Scholar Search Syntax: https://scholar.google.com/intl/en/scholar/help.html
