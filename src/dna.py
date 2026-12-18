"""Local functional fingerprints. Only explicit public evidence is carried into a report."""

import re
from html.parser import HTMLParser

# The id is also a search topic. A language, popularity number or build tool
# alone never creates a functional match.
RULES = {
    "http-client": ("发送 HTTP 请求", "从网站或接口请求数据，也可以向服务提交内容。",
        r"\bhttp(?:/1\.[01])?[- ](?:client|library|requests?\b)|\bapi-client\b|发送\s*(?:网络|http)\s*请求|HTTP\s*客户端"),
    "http-server": ("提供 HTTP 服务", "接收来自网页或其他程序的请求，并返回结果。",
        r"\bhttp[- ]server\b|\bhttp client/server\b|HTTP\s*服务端|HTTP\s*服务器"),
    "api-testing": ("测试接口", "向接口发送测试请求，查看返回结果。", r"\bapi[- ]test(?:ing|er)\b|接口测试|测试\s*API"),
    "websocket": ("双向实时通信", "通过 WebSocket 保持连接，让两端随时互发消息。", r"\bweb-?sockets?\b"),
    "http2": ("使用 HTTP/2", "能通过 HTTP/2 协议传输数据。", r"\bhttp(?:/|-)?2\b"),
    "cookies": ("管理 Cookie", "保存或传递网站用于识别会话的小段数据。", r"\bcookies?\b|会话保持"),
    "connection-pooling": ("复用网络连接", "多次请求可以共用已有的连接。", r"\bconnection[- ]pool(?:ing|s)?\b|连接池|连接复用"),
    "authentication": ("身份验证", "支持在请求中验证用户或程序身份。", r"\b(?:basic|digest|token|user|oauth2?)[ /&-]+(?:digest )?auth(?:entication)?\b|\boauth2?\b|身份验证|身份认证"),
    "file-upload": ("上传文件", "把本地文件发送给远程服务。", r"\b(?:file[- ]uploads?|upload(?:ing)? files?|multipart uploads?)\b|文件上传|上传文件"),
    "streaming-download": ("流式下载", "可以边接收边处理数据，适合大文件。", r"streaming downloads?|streamed downloads?|流式下载|分块下载"),
    "proxy": ("使用代理", "通过代理服务器转发网络请求。", r"\b(?:socks[45]? proxies|socks[45]? proxy|proxy support|http prox(?:y|ies)|supports? proxies)\b|支持代理|代理支持"),
    "timeout": ("设置请求超时", "可以限制等待网络请求的时长。", r"\b(?:connection |request |strict |read |connect )timeouts?\b|请求超时|连接超时"),
    "decompression": ("自动解压响应", "自动解压服务返回的压缩内容。", r"\bautomatic (?:content )?decompression\b|自动解压"),
    "asyncio": ("异步处理请求", "等待一个请求返回时，还可以处理其他工作。", r"\b(?:asyncio|async (?:apis?|client|support)|asynchronous (?:http|requests?)|async http)\b|异步请求"),
    "interceptors": ("拦截请求与响应", "在发出请求或收到结果时，自动加入自己的处理步骤。", r"\b(?:intercept requests? and responses?|request (?:and response )?interceptors?)\b|请求拦截器|拦截请求"),
    "request-cancellation": ("取消请求", "在等待过程中主动中止一次请求。", r"\b(?:cancel (?:an? |ongoing )?requests?|request cancellation|abort (?:a )?requests?)\b|取消请求|中止请求"),
    "web-framework": ("构建 Web 应用", "提供组织和开发网站或 Web 应用的框架。", r"\b(?:web[- ]framework|web application framework|full[- ]stack (?:web|react|vue)|(?:react|vue|javascript|front[- ]?end|python|php) framework|web development, streamlined)\b|网站开发框架|全栈框架|Web\s*框架"),
    "ui-framework": ("构建交互界面", "组织页面视图，响应用户操作和界面变化。",
        r"\b(?:user interfaces?|interactive uis?|building ui|ui[- ]framework|front[- ]?end framework|declarative ui|declarative components)\b|构建用户界面|交互界面"),
    "components": ("复用界面组件", "把页面拆为可重复使用的独立组件。", r"\b(?:reusable (?:ui )?components|ui components?|component[- ](?:library|based)|component libraries|web components)\b|可复用组件|组件库|组件化"),
    "ssr": ("服务端渲染", "服务器先生成网页内容，再把页面发给浏览器。", r"\b(?:server[- ]side render(?:ing|ed)?|ssr)\b|服务端渲染|服务器端渲染"),
    "static-site-generator": ("生成静态网页", "提前把页面生成文件，便于直接部署。", r"\bstatic[- ](?:site[- ]generat(?:ion|or)|sites?|html generation)\b|静态(?:站点|网站|页面)生成"),
    "routing": ("页面路由", "根据网址把访问者带到对应页面。", r"\b(?:file[- ]based routing|page routing|client[- ]side routing|app router|pages router)\b|页面路由|文件路由"),
    "reactivity": ("响应式更新", "数据变化时自动更新依赖这些数据的内容。", r"\b(?:reactivity|reactive (?:system|state)|fine[- ]grained reactive)\b|响应式系统|响应式数据"),
    "compiler": ("编译代码", "把源代码或模板转换为另一种可用形式。", r"\b(?:compiler|compiles? (?:your |the )?(?:code|templates?))\b|编译器|编译模板"),
    "bundler": ("打包应用", "把项目依赖和代码整理成可发布的文件。", r"\b(?:module bundler|javascript bundler|bundler|bundling)\b|前端打包|模块打包"),
    "hot-reload": ("热更新", "开发中修改代码后，可以快速看到更新结果。", r"\b(?:hot[- ]reload(?:ing)?|hot module replacement|hmr|fast refresh)\b|热更新|热重载"),
    "code-editor": ("编辑代码", "在编辑器里打开、修改源代码或文本。", r"\b(?:code edit(?:ing|or)|text[- ]editor|modal editor|editor for developers|neovim is a\b.{0,42}editor)\b|^visual studio code$|代码编辑器|文本编辑器"),
    "debugging": ("调试程序", "帮助定位运行中的代码问题。", r"\b(?:integrated debugger|lightweight debugging|debug adapter|debugger|debugging support)\b|断点调试|代码调试"),
    "code-completion": ("代码补全", "输入代码时提供候选内容。", r"\b(?:code[- ]completion|autocompletion|intellisense|autocomplete)\b|代码补全|智能补全"),
    "syntax-highlighting": ("语法高亮", "用不同颜色区分关键字、变量和其他语法元素。", r"\bsyntax[- ]highlighting\b|语法高亮"),
    "collaboration": ("多人协作", "多人可以共同编辑或同步工作。", r"\b(?:real[- ]time collaboration|collaborative editing|multiplayer code editor|pair programming)\b|协作编辑|实时协作"),
    "plugin-system": ("扩展插件", "可以通过插件增加额外功能。", r"\b(?:plugin[- ](?:api|architecture|system|support)|extensibility model|extension marketplace|supports? plugins|extensible via plugins)\b|插件系统|插件扩展|扩展市场"),
    "terminal": ("内置终端", "在工具里打开终端并执行命令。", r"\b(?:integrated|built[- ]in|embedded) terminal\b|内置终端|集成终端"),
    "git-client": ("管理 Git 版本", "查看变更、提交代码或操作 Git 仓库。", r"\bgit[- ](?:client|integration|gui)\b|Git\s*客户端|集成\s*Git"),
    "repository-analysis": ("分析代码仓库", "从仓库资料或提交历史提取项目信息。", r"\b(?:repository|repo|github|codebase)[ -](?:analy[zs](?:is|er)|analytics|statistics|stats)\b|仓库分析|项目分析器"),
    "static-analysis": ("静态检查代码", "读取源码以发现代码问题或不符合规范的写法。", r"\b(?:static[- ](?:code[- ])?analysis|linter|linting)\b|静态(?:代码)?分析|代码检查"),
    "test-automation": ("自动化测试", "批量运行并检查测试用例。", r"\b(?:test[- ]automation|test runner|testing framework|end[- ]to[- ]end testing)\b|自动化测试|测试框架"),
    "chatbot": ("智能对话", "通过聊天界面或程序进行多轮问答。", r"\b(?:chat[- ]?bot|conversational ai|chat assistant|ai chat|chat with)\b|聊天机器人|智能对话|智能问答"),
    "llm-inference": ("运行语言模型", "加载语言模型并生成结果。", r"\b(?:llm[- ]inference|llm serving|run (?:large language models|llms?|models) locally|language model inference)\b|大模型推理|本地运行大模型|本地推理"),
    "rag": ("检索增强问答", "先从资料中检索内容，再用模型生成答案。", r"\b(?:retrieval[- ]augmented[- ]generation|rag)\b|检索增强"),
    "ai-agents": ("自动执行 AI 任务", "让智能体协调工具，分步骤完成任务。", r"\b(?:ai[- ]agents?|agentic workflow|llm[- ]agents?|coding agents?)\b|智能体"),
    "machine-learning": ("机器学习", "训练模型或用模型对新数据作出预测。", r"\b(?:machine[- ]learning|deep[- ]learning|neural networks?)\b|机器学习|深度学习"),
    "image-generation": ("生成图片", "用文字等输入生成图像。", r"\b(?:text[- ]to[- ]image|image[- ]generation|generate images)\b|文生图|生成图片|图像生成"),
    "image-editing": ("编辑图片", "对图像进行调整或处理。", r"\b(?:image[- ](?:editing|processing|editor)|photo editor|image manipulation)\b|图像处理|图片编辑|修图"),
    "ocr": ("提取图片中的文字", "识别图片或扫描件里的文字。", r"\b(?:ocr|optical character recognition)\b|文字识别|文本识别"),
    "speech-to-text": ("语音转文字", "将音频中的讲话内容转换成文字。", r"\b(?:speech[- ](?:to[- ]text|recognition)|audio transcription|automatic transcription|asr)\b|语音识别|语音转(?:文字|写)|音频转写"),
    "text-to-speech": ("文字转语音", "把输入的文字合成为声音。", r"\b(?:text[- ]to[- ]speech|tts|speech synthesis)\b|语音合成|文字转语音"),
    "translation": ("翻译内容", "在不同语言之间转换文字或语音。", r"\b(?:machine[- ]translation|speech translation|translator|translate (?:text|documents?|subtitles?|web ?pages?))\b|机器翻译|翻译工具|字幕翻译|语音翻译|自动翻译"),
    "subtitles": ("处理字幕", "生成、下载、编辑或转换字幕文件。", r"\b(?:subtitles?|captioning)\b|字幕"),
    "video-downloader": ("下载视频", "把在线视频保存到本地。", r"\b(?:video[- ]downloads?|video[- ]downloader|download(?:ing)? videos?|audio/video downloader|youtube downloader)\b|视频下载|下载视频"),
    "video-editing": ("编辑视频", "剪辑、合成或处理视频内容。", r"\bvideo[- ](?:editing|editor|processing)\b|视频剪辑|视频编辑|视频处理"),
    "video-converter": ("转换媒体格式", "对音视频进行转码或格式转换。", r"\b(?:video converter|media converter|transcoding|transcode (?:video|audio))\b|音视频转码|格式转换|视频转码"),
    "media-player": ("播放媒体", "打开并播放视频或音乐。", r"\b(?:media|music|video|audio)[- ]player\b|视频播放|音乐播放|播放器"),
    "screen-recording": ("录制屏幕", "把屏幕上的操作录成视频。", r"\bscreen[- ]record(?:ing|er)\b|录屏|屏幕录制"),
    "pdf": ("处理 PDF", "阅读、转换或编辑 PDF 文档。", r"\bpdf[- ](?:reader|processing|editor|converter|viewer|parser|tools?)\b|PDF\s*(?:阅读|处理|编辑|转换)"),
    "note-taking": ("记录笔记", "创建、整理和查找笔记。", r"\b(?:note[- ]taking|notes app|personal knowledge management|note[- ]keeping)\b|笔记软件|笔记管理|知识库管理"),
    "file-sync": ("同步文件", "让多台设备或目录中的文件保持一致。", r"\bfile[- ]sync(?:hronization|ing)?\b|文件同步|同步文件"),
    "backup": ("备份数据", "保存可用于恢复的数据副本。", r"\b(?:backup (?:tool|solution|software)|data backup|back up files|backup and restore)\b|备份工具|数据备份|备份恢复"),
    "file-sharing": ("分享文件", "将文件传给其他设备或用户。", r"\bfile[- ](?:sharing|transfer)\b|文件共享|文件传输|文件分享"),
    "database": ("存储和查询数据", "在数据库中写入、读取和管理数据。", r"\b(?:database (?:engine|system|server)|(?:relational|vector|sql|embedded|document|in[- ]memory)[- ]database|key[- ]value store)\b|数据库引擎|向量数据库|关系型数据库"),
    "search-engine": ("搜索内容", "按关键词或语义检索数据。", r"\b(?:search[- ]engine|full[- ]text[- ]search|semantic search|vector search)\b|搜索引擎|全文搜索|语义搜索|向量搜索"),
    "data-visualization": ("可视化数据", "把数据转换成图表或交互视图。", r"\b(?:data[- ]visuali[sz]ation|charting library|interactive charts)\b|数据可视化|绘制图表"),
    "web-scraping": ("提取网页数据", "从网页中收集和整理公开内容。", r"\b(?:web[- ](?:scraping|scraper|crawler|crawling)|scraping framework)\b|网页抓取|网络爬虫|网页采集"),
    "browser-automation": ("自动操作浏览器", "按步骤在浏览器中完成点击、填表等操作。", r"\bbrowser[- ]automation\b|浏览器自动化"),
    "workflow-automation": ("自动化工作流", "把多步操作串联起来，按条件自动执行。", r"\b(?:workflow[- ]automation|automate workflows|automation platform)\b|工作流自动化|自动化工作流"),
    "markdown": ("编辑或渲染 Markdown", "处理轻量标记文档，生成可读页面。", r"\bmarkdown[- ](?:editor|parser|preview|renderer)\b|Markdown\s*(?:编辑|解析|预览|渲染)"),
    "cli": ("命令行操作", "可以在终端输入命令使用项目。", r"\b(?:command[- ]line (?:client|tool|interface|application)|cli (?:tool|client))\b|命令行工具|命令行界面"),
}

# Specific module names can corroborate a capability even if the prose is brief.
MODULES = {
    "compiler": "compiler compiler-core compiler-sfc compiler-dom react-compiler next-swc swc",
    "ssr": "server-renderer compiler-ssr react-server react-dom-server",
    "reactivity": "reactivity reactivity-transform",
    "routing": "router react-router vue-router next-router",
    "components": "components ui-components",
    "hot-reload": "hot-reload react-refresh",
    "bundler": "turbopack webpack rollup",
    "debugging": "debugger debug-adapter helix-dap",
    "syntax-highlighting": "syntax-highlighting syntax_highlight",
    "plugin-system": "extensions plugins plugin-system",
    "terminal": "terminal terminal_view",
    "git-client": "git git_ui",
    "authentication": "auth.py authentication.py _auth.py",
    "cookies": "cookies.py cookiejar.py cookie_jar.py",
    "connection-pooling": "connectionpool.py",
    "websocket": "websocket.py client_ws.py web_ws.py",
    "cli": "cli",
}
MODULE_IDS = {word: key for key, words in MODULES.items() for word in words.split()}
PATTERNS = {key: re.compile(pattern, re.I) for key, (_, _, pattern) in RULES.items()}
SECONDARY = {"cli", "plugin-system", "compiler", "authentication", "timeout", "asyncio", "http2", "components"}
MODULE_IDS.update({"adapter-static":"static-site-generator","http2":"http2","signals":"reactivity"})
PRIMARY = {"http-client", "http-server", "code-editor", "web-framework", "ui-framework",
           "speech-to-text", "text-to-speech", "video-downloader", "image-generation",
           "chatbot", "repository-analysis", "llm-inference", "ai-agents", "database"}
STOP = re.compile(r"^(?:contribut\w*|donat\w*|sponsors?|community|credits|acknowledg\w*|license|alternatives?|comparisons?|related projects|roadmap|planned features|todo|changelog|贡献.*|赞助.*|致谢|许可证|未来计划|路线图|待办|相关项目)\b", re.I)
NEGATIVE = re.compile(r"\b(?:no|not|without|unsupported|planned|todo|coming soon|future work|doesn.t|don.t|removed|deprecated|lacks?|unavailable|roadmap|will (?:add|support)|plan to)\b|不支持|无法|暂未|尚未|计划|待实现|待开发|还没|已移除|暂不|敬请期待|即将推出|路线图|\[\s*\]|❌", re.I)
FEATURES = re.compile(r"features?|capabilit|highlights|功能|特性|亮点", re.I)


def skip_heading(text):
    # Strip emoji and numbering before checking section names.
    return STOP.search(re.sub(r"^[\W\d_]+", "", text)) is not None


class Readme(HTMLParser):
    """Extract bounded prose from GitHub's rendered Markdown, not scripts or code."""
    boundaries = {"p", "br", "li", "div", "ul", "ol", "tr", "blockquote", "pre", "table"}
    opaque = {"script", "style", "svg", "pre", "table", "del", "s"}

    def __init__(self):
        super().__init__()
        self.rows, self.parts, self.hidden = [], [], []
        self.title = self.bullet = self.feature = False
        self.skip_level = 0

    def flush(self):
        value = " ".join("".join(self.parts).split()).strip(" ·|")
        self.parts.clear()
        if value and not self.skip_level and len(self.rows) < 220:
            self.rows.append((value[:480], self.bullet and self.feature))

    def handle_starttag(self, tag, attrs):
        if tag in self.opaque:
            self.flush()
            self.hidden.append(tag)
        if self.hidden:
            return
        if tag in self.boundaries or re.fullmatch("h[1-6]", tag):
            self.flush()
        if re.fullmatch("h[1-6]", tag):
            self.title = True
        if tag == "li":
            self.bullet = True
        if tag == "input" and dict(attrs).get("type") == "checkbox" and "checked" not in dict(attrs):
            self.parts.append("[ ] ")

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if self.title and re.fullmatch("h[1-6]", tag):
            text = "".join(self.parts).strip()
            level = int(tag[1])
            if self.skip_level >= level:
                self.skip_level = 0
            if skip_heading(text) and not self.skip_level:
                self.skip_level = level
            self.feature = bool(FEATURES.search(text))
            self.title = False
            self.flush()
        if tag in self.boundaries:
            self.flush()
        if tag == "li":
            self.bullet = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def readme_rows(html):
    reader = Readme()
    reader.feed(html[:300_000])
    reader.close()
    reader.flush()
    return reader.rows


def clean_markdown(text):
    """Fallback for repository pages that only expose a raw Markdown file."""
    rows = []
    code = feature = False
    skip_level = 0
    for line in text[:80_000].splitlines():
        line = line.strip()[:500]
        if line.startswith(('\x60\x60\x60', '~~~')):
            code = not code
        if code or not line or line.startswith(("<", "![", "[!", "|", "\x60\x60\x60", "~~~")):
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            line = line.lstrip("# ").strip()
            if skip_level >= level:
                skip_level = 0
            if not skip_level and skip_heading(line):
                skip_level = level
            feature = bool(FEATURES.search(line))
        if not skip_level:
            text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
            rows.append((text.strip("*- \x60")[:480], feature and line.startswith(("-", "*"))))
        if len(rows) >= 220:
            break
    return rows


def excerpt(value, offset):
    start = max(0, min(offset - 34, len(value) - 105))
    return ("…" if start else "") + value[start:start+105] + ("…" if start+105 < len(value) else "")


def fingerprint(report, rows=(), modules=()):
    """Deterministic evidence collection. Never score based on owner or repo name."""
    if report.get("empty"):
        return []
    found = {}
    candidates = []

    def add(key, origin, text, weight):
        item = found.setdefault(key, {"id":key, "label":RULES[key][0], "detail":RULES[key][1],
                                      "proof":[], "weight":0})
        if origin not in [p["source"] for p in item["proof"]]:
            item["proof"].append({"source":origin, "text":text})
            item["weight"] += weight

    def parse(value, origin, weight):
        matched = False
        for sentence in re.split(r"(?<=[.!?])\s+|(?<=[。！？；;])\s*|\n", value):
            if not sentence or NEGATIVE.search(sentence):
                continue
            if re.search(r"\b(?:requires?|prerequisites?|compiler invocations|repros?|408 request timeout|search engine optimi[sz]ation)\b|需要安装|运行环境要求", sentence, re.I):
                continue
            for key, pattern in PATTERNS.items():
                hit = pattern.search(sentence)
                if hit or (origin == "主题" and key == sentence.lower()):
                    if key == "debugging" and sentence == "debugging":
                        continue
                    if key == "http2" and origin == "README" and re.search(r"Chromium|browser only|or HTTP/3 connection", sentence, re.I):
                        continue
                    add(key, origin, excerpt(sentence, hit.start() if hit else 0), weight)
                    matched = True
        return matched

    parse(report.get("description") or "", "简介", 8)
    for tag in report.get("topics") or []:
        if isinstance(tag,str):
            parse(tag[:80], "主题", 4)
    if not rows:
        rows = [(text, False) for text in report.get("headings", [])]
    for line, is_feature in rows:
        if not parse(line, "README", 5 if is_feature else 3) and is_feature:
            brief = re.split(r"[:：]|\s[—–-]\s",line,maxsplit=1)[0].strip(" *\x60。.")
            if (3 <= len(brief) <= 44 and not NEGATIVE.search(line) and not re.search(r"https?://|[<>]",line)
                    and not re.match(r"^(?:free|easy|fast|simple|lightweight|open source|written in|install|supports? (?:linux|windows|macos)|cross[- ]platform|轻量|免费|开源|简单|易用|跨平台)\b",brief,re.I)):
                candidates.append((brief,line))
    for path in [f["path"] for f in report.get("files", []) if f["dir"]] + list(modules):
        key = MODULE_IDS.get(path.rsplit("/",1)[-1].lower())
        if key:
            add(key,"目录",path[:280],3)
    for key in list(found):
        if key in {"cookies","timeout","decompression","proxy","connection-pooling","streaming-download","http2","interceptors","request-cancellation"} and not (found.keys() & {"http-client","http-server","api-testing"}):
            del found[key]
    ranked = sorted(found.values(), key=lambda x: (x["id"] not in PRIMARY, x["id"] in SECONDARY, -x["weight"]))
    for item in ranked:
        del item["weight"]
        item["proof"] = item["proof"][:3]
    if not ranked:
        # Keep independently named features where there is no dictionary entry.
        # They only match the same phrase, never an approximate translated one.
        seen = set()
        for title,line in candidates:
            key = "doc:" + title.casefold()
            if key not in seen:
                ranked.append(dict(id=key,label=title,detail="项目在功能清单中列出了这一项。",proof=[dict(source="README",text=excerpt(line,0))]))
                seen.add(key)
            if len(seen) == 5:
                break
    return ranked[:12]
