import os
from dataclasses import dataclass, field
from typing import Optional

from config import SUPPORTED_EXTENSIONS, MIN_COMMENT_RATIO, REQUIRED_KEYWORDS, REPO_PATH, IGNORED_FOLDERS, IGNORED_FILE_PATTERNS


@dataclass
class FileAnalysisResult:
    file_path: str
    total_lines: int = 0
    comment_lines: int = 0
    blank_lines: int = 0
    code_lines: int = 0
    comment_ratio: float = 0.0
    found_keywords: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    is_supported: bool = True
    is_filtered: bool = False
    filter_reason: str = ""

    @property
    def passed(self) -> bool:
        return len(self.issues) == 0


@dataclass
class AnalysisReport:
    files: list = field(default_factory=list)
    overall_comment_ratio: float = 0.0
    total_files: int = 0
    filtered_files: int = 0
    files_with_issues: int = 0
    issues_summary: list = field(default_factory=list)
    commit_count: int = 1


class FileFilter:
    def __init__(self):
        self.ignored_folders = IGNORED_FOLDERS
        self.ignored_file_patterns = IGNORED_FILE_PATTERNS

    def should_filter(self, file_path: str) -> tuple:
        normalized_path = file_path.replace("\\", "/")
        path_parts = normalized_path.split("/")

        for part in path_parts:
            if part.lower() in self.ignored_folders:
                return True, f"忽略文件夹: {part}"

        basename = os.path.basename(file_path)
        for pattern in self.ignored_file_patterns:
            if pattern in basename:
                return True, f"匹配忽略模式: {pattern}"

        return False, ""


class CodeAnalyzer:
    def __init__(self):
        self.supported_extensions = SUPPORTED_EXTENSIONS
        self.file_filter = FileFilter()

    def _get_file_extension(self, file_path: str) -> str:
        _, ext = os.path.splitext(file_path)
        return ext.lower()

    def _count_comment_lines(self, content: str, config: dict) -> tuple:
        lines = content.split("\n")
        comment_lines = 0
        blank_lines = 0
        in_block_comment = False

        for line in lines:
            stripped = line.strip()

            if not stripped:
                blank_lines += 1
                continue

            if in_block_comment:
                comment_lines += 1
                if config["block_end"] and config["block_end"] in stripped:
                    in_block_comment = False
                continue

            if config["block_start"] and config["block_start"] in stripped:
                comment_lines += 1
                if config["block_end"] and config["block_end"] not in stripped:
                    in_block_comment = True
                continue

            if config["comment_pattern"] and stripped.startswith(config["comment_pattern"]):
                comment_lines += 1
                continue

        return comment_lines, blank_lines

    def _find_keywords(self, content: str) -> list:
        found = []
        lines = content.split("\n")
        for i, line in enumerate(lines, 1):
            for keyword in REQUIRED_KEYWORDS:
                if keyword in line:
                    found.append({"keyword": keyword, "line": i, "content": line.strip()})
        return found

    def analyze_file(self, file_path: str) -> FileAnalysisResult:
        result = FileAnalysisResult(file_path=file_path)

        should_filter, reason = self.file_filter.should_filter(file_path)
        if should_filter:
            result.is_filtered = True
            result.filter_reason = reason
            return result

        ext = self._get_file_extension(file_path)

        if ext not in self.supported_extensions:
            result.is_supported = False
            result.issues.append(f"不支持的文件类型: {ext}")
            return result

        config = self.supported_extensions[ext]
        full_path = os.path.join(REPO_PATH, file_path)

        if not os.path.exists(full_path):
            result.issues.append("文件不存在")
            return result

        try:
            with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except Exception as e:
            result.issues.append(f"读取文件失败: {e}")
            return result

        lines = content.split("\n")
        result.total_lines = len(lines)
        result.comment_lines, result.blank_lines = self._count_comment_lines(content, config)
        result.code_lines = result.total_lines - result.comment_lines - result.blank_lines

        if result.code_lines > 0:
            result.comment_ratio = result.comment_lines / result.code_lines
        else:
            result.comment_ratio = 0.0

        if result.comment_ratio < MIN_COMMENT_RATIO:
            result.issues.append(
                f"注释比例过低: {result.comment_ratio:.1%} (最低要求 {MIN_COMMENT_RATIO:.0%})"
            )

        result.found_keywords = self._find_keywords(content)

        return result

    def analyze_files(self, file_paths: list, commit_count: int = 1) -> AnalysisReport:
        report = AnalysisReport()
        report.commit_count = commit_count

        unique_files = list(set(file_paths))
        report.total_files = len(unique_files)

        for file_path in unique_files:
            result = self.analyze_file(file_path)
            report.files.append(result)

            if result.is_filtered:
                report.filtered_files += 1
                continue

            if result.issues:
                report.files_with_issues += 1
                report.issues_summary.append({
                    "file": file_path,
                    "issues": result.issues,
                })

        analyzed_files = [f for f in report.files if not f.is_filtered]
        total_code_lines = sum(f.code_lines for f in analyzed_files)
        total_comment_lines = sum(f.comment_lines for f in analyzed_files)

        if total_code_lines > 0:
            report.overall_comment_ratio = total_comment_lines / total_code_lines

        return report

    def merge_reports(self, reports: list) -> AnalysisReport:
        merged = AnalysisReport()
        merged.commit_count = len(reports)

        all_files = {}
        for report in reports:
            for f in report.files:
                if f.file_path not in all_files:
                    all_files[f.file_path] = f

        merged.files = list(all_files.values())
        merged.total_files = len(merged.files)
        merged.filtered_files = sum(1 for f in merged.files if f.is_filtered)
        merged.files_with_issues = sum(1 for f in merged.files if f.issues and not f.is_filtered)

        analyzed_files = [f for f in merged.files if not f.is_filtered]
        total_code_lines = sum(f.code_lines for f in analyzed_files)
        total_comment_lines = sum(f.comment_lines for f in analyzed_files)

        if total_code_lines > 0:
            merged.overall_comment_ratio = total_comment_lines / total_code_lines

        merged.issues_summary = [{
            "file": f.file_path,
            "issues": f.issues,
        } for f in merged.files if f.issues and not f.is_filtered]

        return merged

    def format_report(self, report: AnalysisReport) -> str:
        lines = []
        lines.append("=" * 60)
        lines.append("代码注释规范检查报告")
        if report.commit_count > 1:
            lines.append(f"(合并 {report.commit_count} 次提交)")
        lines.append("=" * 60)

        filtered_files = [f for f in report.files if f.is_filtered]
        analyzed_files = [f for f in report.files if not f.is_filtered]

        for f in analyzed_files:
            status = "✓ 通过" if f.passed else "✗ 问题"
            lines.append(f"\n[{status}] {f.file_path}")

            if f.is_supported:
                lines.append(f"  总行数: {f.total_lines}")
                lines.append(f"  代码行: {f.code_lines}")
                lines.append(f"  注释行: {f.comment_lines}")
                lines.append(f"  空行数: {f.blank_lines}")
                lines.append(f"  注释比例: {f.comment_ratio:.1%}")

                if f.found_keywords:
                    lines.append(f"  关键词标记 ({len(f.found_keywords)} 个):")
                    for kw in f.found_keywords[:5]:
                        lines.append(f"    - L{kw['line']}: [{kw['keyword']}] {kw['content'][:50]}")

                if f.issues:
                    lines.append("  问题:")
                    for issue in f.issues:
                        lines.append(f"    - {issue}")
            else:
                lines.append("  不支持的文件类型，跳过分析")

        if filtered_files:
            lines.append(f"\n--- 已过滤的文件 ({len(filtered_files)} 个) ---")
            for f in filtered_files:
                lines.append(f"  [跳过] {f.file_path} - {f.filter_reason}")

        lines.append("\n" + "=" * 60)
        lines.append(f"总体注释比例: {report.overall_comment_ratio:.1%}")
        lines.append(f"检查文件数: {report.total_files} (已过滤: {report.filtered_files})")
        lines.append(f"有问题文件数: {report.files_with_issues}")

        if report.issues_summary:
            lines.append("\n问题摘要:")
            for item in report.issues_summary:
                for issue in item["issues"]:
                    lines.append(f"  • {item['file']}: {issue}")

        lines.append("=" * 60)
        return "\n".join(lines)
