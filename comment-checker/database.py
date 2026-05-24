import sqlite3
import time
from datetime import datetime
from typing import Optional, List, Dict
from dataclasses import dataclass

from config import DB_FILE


@dataclass
class AnalysisRecord:
    id: int
    timestamp: float
    date: str
    commit_hash: str
    commit_message: str
    total_files: int
    filtered_files: int
    files_with_issues: int
    overall_comment_ratio: float
    keyword_count: int
    score: float
    details: str


class HistoryDatabase:
    def __init__(self, db_path: str = DB_FILE):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                date TEXT NOT NULL,
                commit_hash TEXT,
                commit_message TEXT,
                total_files INTEGER DEFAULT 0,
                filtered_files INTEGER DEFAULT 0,
                files_with_issues INTEGER DEFAULT 0,
                overall_comment_ratio REAL DEFAULT 0.0,
                keyword_count INTEGER DEFAULT 0,
                score REAL DEFAULT 0.0,
                details TEXT
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_analysis_history_date
            ON analysis_history(date)
        """)

        conn.commit()
        conn.close()

    def save_analysis(self, record: AnalysisRecord) -> int:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO analysis_history (
                timestamp, date, commit_hash, commit_message,
                total_files, filtered_files, files_with_issues,
                overall_comment_ratio, keyword_count, score, details
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.timestamp,
            record.date,
            record.commit_hash,
            record.commit_message,
            record.total_files,
            record.filtered_files,
            record.files_with_issues,
            record.overall_comment_ratio,
            record.keyword_count,
            record.score,
            record.details,
        ))

        record_id = cursor.lastrowid
        conn.commit()
        conn.close()

        print(f"[数据库] 已保存分析记录 ID: {record_id}")
        return record_id

    def get_history(self, days: int = 7) -> List[AnalysisRecord]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cutoff_time = time.time() - (days * 86400)

        cursor.execute("""
            SELECT * FROM analysis_history
            WHERE timestamp >= ?
            ORDER BY timestamp ASC
        """, (cutoff_time,))

        rows = cursor.fetchall()
        conn.close()

        return [AnalysisRecord(**dict(row)) for row in rows]

    def get_daily_summary(self, days: int = 7) -> List[Dict]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cutoff_time = time.time() - (days * 86400)

        cursor.execute("""
            SELECT
                date,
                COUNT(*) as analysis_count,
                AVG(score) as avg_score,
                AVG(overall_comment_ratio) as avg_comment_ratio,
                AVG(keyword_count) as avg_keyword_count,
                MAX(score) as max_score,
                MIN(score) as min_score
            FROM analysis_history
            WHERE timestamp >= ?
            GROUP BY date
            ORDER BY date ASC
        """, (cutoff_time,))

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    def get_latest(self, limit: int = 10) -> List[AnalysisRecord]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM analysis_history
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,))

        rows = cursor.fetchall()
        conn.close()

        return [AnalysisRecord(**dict(row)) for row in reversed(rows)]

    def get_score_trend_data(self, days: int = 7) -> Dict:
        history = self.get_history(days)

        if not history:
            return {"dates": [], "scores": [], "comment_ratios": [], "keyword_counts": []}

        return {
            "dates": [r.date for r in history],
            "scores": [r.score for r in history],
            "comment_ratios": [r.overall_comment_ratio for r in history],
            "keyword_counts": [r.keyword_count for r in history],
            "timestamps": [r.timestamp for r in history],
            "records": history,
        }

    def cleanup_old_records(self, keep_days: int = 30):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cutoff_time = time.time() - (keep_days * 86400)

        cursor.execute("""
            DELETE FROM analysis_history
            WHERE timestamp < ?
        """, (cutoff_time,))

        deleted = cursor.rowcount
        conn.commit()
        conn.close()

        if deleted > 0:
            print(f"[数据库] 已清理 {deleted} 条旧记录")

        return deleted
