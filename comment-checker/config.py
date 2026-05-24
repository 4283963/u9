import os

REPO_PATH = os.path.expanduser("~/Documents/trae_projects/u9")
GIT_DIR = os.path.join(REPO_PATH, ".git")
HEAD_FILE = os.path.join(GIT_DIR, "HEAD")

CHECK_INTERVAL_SECONDS = 10

DEBOUNCE_DELAY_SECONDS = 30

MAX_QUEUE_SIZE = 100

BATCH_FLUSH_INTERVAL = 60

MIN_COMMENT_RATIO = 0.15

REQUIRED_KEYWORDS = ["TODO", "FIXME", "NOTE", "WARNING"]

IGNORED_FOLDERS = {
    "node_modules",
    "vendor",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".git",
    ".svn",
    ".hg",
    "dist",
    "build",
    "target",
    ".idea",
    ".vscode",
    ".settings",
    "third_party",
    "thirdparty",
    "lib",
    "libs",
    "deps",
    "dependencies",
    "packages",
    "Pods",
    ".gradle",
    ".mvn",
    "bower_components",
    "jspm_packages",
    ".next",
    ".nuxt",
    ".cache",
    "coverage",
    ".tox",
}

IGNORED_FILE_PATTERNS = {
    ".min.js",
    ".min.css",
    ".bundle.js",
    ".d.ts",
    ".generated.",
    ".pb.go",
    ".pb.ts",
    "_pb2.py",
    "_pb2_grpc.py",
}

SUPPORTED_EXTENSIONS = {
    ".py": {"comment_pattern": "#", "block_start": '"""', "block_end": '"""'},
    ".js": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".ts": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".java": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".go": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".rs": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".c": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".cpp": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".h": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".hpp": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".cs": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".rb": {"comment_pattern": "#", "block_start": "=begin", "block_end": "=end"},
    ".sh": {"comment_pattern": "#", "block_start": None, "block_end": None},
    ".html": {"comment_pattern": None, "block_start": "<!--", "block_end": "-->"},
    ".css": {"comment_pattern": None, "block_start": "/*", "block_end": "*/"},
    ".scss": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".less": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".sql": {"comment_pattern": "--", "block_start": "/*", "block_end": "*/"},
    ".lua": {"comment_pattern": "--", "block_start": "--[[", "block_end": "]]"},
    ".r": {"comment_pattern": "#", "block_start": None, "block_end": None},
    ".swift": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
    ".kt": {"comment_pattern": "//", "block_start": "/*", "block_end": "*/"},
}

NOTIFICATION_TITLE = "代码注释规范检查"

STATE_FILE = os.path.join(os.path.dirname(__file__), ".last_commit")

DB_FILE = os.path.join(os.path.dirname(__file__), "history.db")

TREND_DAYS = 7

SCORE_WEIGHTS = {
    "comment_ratio": 0.6,
    "keyword_count": 0.2,
    "file_coverage": 0.2,
}

TREND_WINDOW_WIDTH = 800
TREND_WINDOW_HEIGHT = 500
