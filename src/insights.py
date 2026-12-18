"""Explain observable evidence. No repository code is executed or installed."""

import re


DESCRIPTIONS = {
    "react/react": "用于构建 Web 和原生应用用户界面的 JavaScript 库。",
    "facebook/react": "用于构建 Web 和原生应用用户界面的 JavaScript 库。",
    "vuejs/core": "Vue 3 的核心源码，用于构建网页和交互式用户界面的 JavaScript 框架。",
    "vercel/next.js": "基于 React 的全栈开发框架，用于构建网站和 Web 应用。",
    "microsoft/vscode": "Visual Studio Code 的开源编辑器源码，支持代码编辑、调试和扩展。",
    "vitejs/vite": "帮助开发者快速启动本地网页并打包发布的前端构建工具。",
    "tailwindlabs/tailwindcss": "使用小型 CSS 工具类组合网页样式的前端框架。",
    "python/cpython": "Python 语言的参考实现，包含解释器和标准库。",
    "torvalds/linux": "Linux 内核源码，负责管理硬件设备、内存、进程和文件系统。",
    "expressjs/express": "基于 Node.js 的轻量级 Web 框架，用来搭建网站和后端接口。",
    "openai/openai-python": "帮助 Python 程序调用 OpenAI API 的官方客户端库。",
    "psf/requests": "简化 Python 网络请求和接口访问的 HTTP 客户端库。",
    "flutter/flutter": "使用一套代码构建移动端、桌面和网页应用的开发框架。",
    "nodejs/node": "让 JavaScript 可以在浏览器之外运行的跨平台运行环境。",
    "tensorflow/tensorflow": "用于开发和部署机器学习模型的开源平台。",
}

TYPES = [
    (r"\b(awesome|curated list|collection of|cheat ?sheets?|resources)\b", "资源合集"),
    (r"\b(course|tutorials?|learning|examples?|exercises)\b", "学习资料或示例"),
    (r"\b(machine learning|llms?|deep learning|neural network|artificial intelligence|ai)\b", "人工智能相关项目"),
    (r"\b(database|data store|sql engine)\b", "数据库相关项目"),
    (r"\b(editor|ide)\b", "编辑器或开发环境"),
    (r"\b(ui components?|design system|component library)\b", "界面组件库"),
    (r"\b(cli|command[- ]line)\b", "命令行工具"),
    (r"\b(framework)\b", "开发框架"),
    (r"\b(library|sdk|bindings|client for|wrapper for)\b", "程序库或开发工具包"),
    (r"\b(browser extension|plugin|add-on)\b", "扩展插件"),
    (r"\b(website|homepage|personal blog|portfolio)\b", "网站项目"),
    (r"\b(desktop app|desktop application)\b", "桌面应用"),
]

FILE_TOOLS = {
    "package.json": "Node.js", "pnpm-lock.yaml": "pnpm", "yarn.lock": "Yarn",
    "package-lock.json": "npm", "bun.lock": "Bun", "bun.lockb": "Bun",
    "pyproject.toml": "Python", "requirements.txt": "Python", "poetry.lock": "Poetry",
    "uv.lock": "uv", "cargo.toml": "Cargo", "go.mod": "Go Modules", "gemfile": "Bundler",
    "pom.xml": "Maven", "build.gradle": "Gradle", "build.gradle.kts": "Gradle",
    "cmakelists.txt": "CMake", "tsconfig.json": "TypeScript", "composer.json": "Composer",
    "dockerfile": "Docker", "docker-compose.yml": "Docker Compose", "compose.yaml": "Docker Compose",
    "pubspec.yaml": "Dart", "makefile": "Make", "mix.exs": "Mix",
}

DEPS = {"react": "React", "vue": "Vue", "next": "Next.js", "@angular/core": "Angular",
        "svelte": "Svelte", "typescript": "TypeScript", "nuxt": "Nuxt", "vite": "Vite",
        "webpack": "webpack", "tailwindcss": "Tailwind CSS", "express": "Express",
        "electron": "Electron", "jest": "Jest", "vitest": "Vitest", "eslint": "ESLint",
        "prettier": "Prettier", "rollup": "Rollup", "babel-core": "Babel", "@babel/core": "Babel"}


def enrich(report, package):
    paths = {item["path"].lower(): item["path"] for item in report["files"]}
    docs = paths | {path.lower(): path for path in report["docs"]}
    tools = {}
    for path, tool in FILE_TOOLS.items():
        if path in paths:
            tools[tool] = paths[path]
    for kind in ("dependencies", "devDependencies", "peerDependencies"):
        field = package.get(kind)
        if isinstance(field, dict):
            for key, name in DEPS.items():
                if key in field:
                    tools.setdefault(name, "package.json · " + kind)
    report["tools"] = tools
    report["overview"] = DESCRIPTIONS.get(report["name"].lower()) or report["description"]
    lang = report["languages"][0]["name"] if report["languages"] else None
    corpus = " ".join([report["description"], *filter(None, report["topics"])])
    category = next((value for regex, value in TYPES if re.search(regex, corpus, re.I)), None)
    report["category"] = category
    if not report["overview"]:
        report["overview"] = ("主要使用 " + lang + " 的" if lang else "") + (category or "公开仓库") + "。作者尚未填写项目简介。"
    if report["empty"]:
        report["overview"] = "仓库还没有提交，暂时没有可分析的代码。"
    def locate(regex):
        return next((path for low, path in docs.items() if re.search(regex, low)), None)
    report["guide"] = {
        "readme": locate(r"(^|/)readme(\.|$)"),
        "examples": locate(r"^(examples?|samples?|demo|playground|tutorials?)$"),
        "docs": locate(r"^(docs?|documentation|website)$"),
        "source": locate(r"^(src|packages|lib|app|source|cmd|crates|server|client)$"),
        "tests": locate(r"^(__tests__|tests?|spec|testing|e2e)$"),
        "contribute": locate(r"(^|/)contributing(\.|$)"),
        "license": locate(r"^(licen[cs]e|copying)(\.|$)"),
    }
