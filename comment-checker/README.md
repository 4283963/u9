# 代码注释规范检查工具

## 功能说明

这是一个代码注释规范检查工具，包含三个模块：

1. **监控服务 (monitor)** - 监控本地 Git 仓库，检测新的提交
2. **静态分析核心 (analyzer)** - 分析改动文件的注释比例和关键词
3. **桌面通知程序 (notifier)** - 通过桌面弹窗通知检查结果

## 安装

无需额外安装第三方依赖，直接使用 Python 3 标准库运行。

如需 Windows 通知支持，可安装：
```bash
pip install win10toast
```

## 配置

编辑 `config.py` 文件进行配置：

- `REPO_PATH`: 要监控的 Git 仓库路径
- `CHECK_INTERVAL_SECONDS`: 检查间隔时间（秒）
- `MIN_COMMENT_RATIO`: 最低注释比例要求
- `REQUIRED_KEYWORDS`: 需要检测的关键词列表

## 使用方法

### 持续监控模式

```bash
cd comment-checker
python main.py
```

程序会持续监控仓库，当检测到新提交时自动分析并通知。

### 单次检查模式

```bash
python main.py --once
```

只检查一次是否有新提交并分析。

## 支持的文件类型

- Python (.py)
- JavaScript (.js)
- TypeScript (.ts)
- Java (.java)
- Go (.go)
- Rust (.rs)
- C/C++ (.c, .cpp, .h, .hpp)
- C# (.cs)
- Ruby (.rb)
- Shell (.sh)
- HTML (.html)
- CSS (.css)
- SCSS (.scss)
- LESS (.less)
- SQL (.sql)
- Lua (.lua)
- R (.r)
- Swift (.swift)
- Kotlin (.kt)

## 检查内容

1. **注释比例** - 代码行与注释行的比例（默认最低 15%）
2. **关键词检测** - 检测 TODO、FIXME、NOTE、WARNING 等关键词

## 退出

按 `Ctrl+C` 退出程序。
