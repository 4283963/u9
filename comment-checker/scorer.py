from typing import List, Dict

from config import SCORE_WEIGHTS, MIN_COMMENT_RATIO, REQUIRED_KEYWORDS


class ScoreCalculator:
    def __init__(self):
        self.weights = SCORE_WEIGHTS

    def calculate_comment_ratio_score(self, comment_ratio: float) -> float:
        target_ratio = max(MIN_COMMENT_RATIO, 0.15)
        if comment_ratio >= target_ratio * 2:
            return 100.0
        elif comment_ratio >= target_ratio:
            ratio = (comment_ratio - target_ratio) / target_ratio
            return 70.0 + ratio * 30.0
        else:
            ratio = comment_ratio / target_ratio
            return ratio * 70.0

    def calculate_keyword_score(self, keyword_count: int, file_count: int) -> float:
        if file_count == 0:
            return 50.0

        keywords_per_file = keyword_count / file_count
        if keywords_per_file >= 3:
            return 100.0
        elif keywords_per_file >= 1:
            return 70.0 + (keywords_per_file - 1) * 30.0
        elif keywords_per_file >= 0.5:
            return 40.0 + keywords_per_file * 60.0
        else:
            return max(10.0, keywords_per_file * 80.0)

    def calculate_file_coverage_score(self, files_with_issues: int, total_files: int) -> float:
        if total_files == 0:
            return 100.0

        pass_rate = (total_files - files_with_issues) / total_files
        return pass_rate * 100.0

    def calculate_overall_score(self, report) -> float:
        comment_ratio_score = self.calculate_comment_ratio_score(report.overall_comment_ratio)
        keyword_score = self.calculate_keyword_score(
            self._count_total_keywords(report),
            report.total_files - report.filtered_files
        )
        file_coverage_score = self.calculate_file_coverage_score(
            report.files_with_issues,
            report.total_files - report.filtered_files
        )

        overall_score = (
            comment_ratio_score * self.weights["comment_ratio"] +
            keyword_score * self.weights["keyword_count"] +
            file_coverage_score * self.weights["file_coverage"]
        )

        return round(overall_score, 2)

    def _count_total_keywords(self, report) -> int:
        total = 0
        for f in report.files:
            if not f.is_filtered:
                total += len(f.found_keywords)
        return total

    def get_score_breakdown(self, report) -> Dict:
        analyzed_files = report.total_files - report.filtered_files
        keyword_count = self._count_total_keywords(report)

        comment_ratio_score = self.calculate_comment_ratio_score(report.overall_comment_ratio)
        keyword_score = self.calculate_keyword_score(keyword_count, analyzed_files)
        file_coverage_score = self.calculate_file_coverage_score(
            report.files_with_issues, analyzed_files
        )

        return {
            "overall": self.calculate_overall_score(report),
            "comment_ratio": {
                "value": round(report.overall_comment_ratio, 4),
                "score": round(comment_ratio_score, 2),
                "weight": self.weights["comment_ratio"],
            },
            "keyword_count": {
                "value": keyword_count,
                "score": round(keyword_score, 2),
                "weight": self.weights["keyword_count"],
            },
            "file_coverage": {
                "value": report.files_with_issues,
                "total": analyzed_files,
                "score": round(file_coverage_score, 2),
                "weight": self.weights["file_coverage"],
            },
        }

    def get_score_grade(self, score: float) -> str:
        if score >= 90:
            return "优秀"
        elif score >= 80:
            return "良好"
        elif score >= 70:
            return "中等"
        elif score >= 60:
            return "及格"
        else:
            return "不及格"

    def get_score_color(self, score: float) -> str:
        if score >= 90:
            return "#4CAF50"
        elif score >= 80:
            return "#8BC34A"
        elif score >= 70:
            return "#FFC107"
        elif score >= 60:
            return "#FF9800"
        else:
            return "#F44336"
