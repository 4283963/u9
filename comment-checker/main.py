import sys
import os
import signal
import time
import threading
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from config import NOTIFICATION_TITLE, REPO_PATH, DEBOUNCE_DELAY_SECONDS, BATCH_FLUSH_INTERVAL
from monitor import GitMonitor, CommitQueue, PendingCommit
from analyzer import CodeAnalyzer
from notifier import Notifier
from database import HistoryDatabase, AnalysisRecord
from scorer import ScoreCalculator


class CommentChecker:
    def __init__(self):
        self.monitor = GitMonitor(debounce_delay=DEBOUNCE_DELAY_SECONDS)
        self.analyzer = CodeAnalyzer()
        self.notifier = Notifier()
        self.queue = CommitQueue()
        self.db = HistoryDatabase()
        self.scorer = ScoreCalculator()
        self.running = True
        self._processing_lock = threading.Lock()
        self._is_processing = False
        self._last_commit_info = None

        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        print("\n[主程序] 收到停止信号，正在退出...")
        self.running = False
        self.monitor.cleanup()

        if self._is_processing:
            print("[主程序] 等待当前分析完成...")

        self._flush_queue(force=True)
        self.db.cleanup_old_records()
        sys.exit(0)

    def _save_to_history(self, report, commit_info, pending_commits):
        try:
            score = self.scorer.calculate_overall_score(report)
            keyword_count = sum(len(f.found_keywords) for f in report.files if not f.is_filtered)

            record = AnalysisRecord(
                id=0,
                timestamp=time.time(),
                date=datetime.now().strftime("%Y-%m-%d"),
                commit_hash=commit_info.hash if commit_info else "",
                commit_message=commit_info.message if commit_info else "",
                total_files=report.total_files,
                filtered_files=report.filtered_files,
                files_with_issues=report.files_with_issues,
                overall_comment_ratio=report.overall_comment_ratio,
                keyword_count=keyword_count,
                score=score,
                details=json.dumps({
                    "score_breakdown": self.scorer.get_score_breakdown(report),
                    "commit_count": len(pending_commits),
                }, default=str),
            )

            self.db.save_analysis(record)

            grade = self.scorer.get_score_grade(score)
            print(f"[历史] 评分已保存，分数: {score:.1f} ({grade})")

        except Exception as e:
            print(f"[历史] 保存历史记录失败: {e}")

    def _flush_queue(self, force: bool = False):
        if not self.queue.should_flush(force):
            return

        with self._processing_lock:
            if self._is_processing:
                return

            self._is_processing = True

        try:
            pending_commits = self.queue.flush()
            if not pending_commits:
                return

            print(f"[分析] 开始批量处理 {len(pending_commits)} 次提交...")

            all_changed_files = []
            last_commit_info = None

            for pc in pending_commits:
                all_changed_files.extend(pc.changed_files)
                last_commit_info = pc.commit_info

            if last_commit_info:
                title = f"批量提交分析: {last_commit_info.hash[:8]}"
                message = f"{last_commit_info.message}\n作者: {last_commit_info.author}\n共 {len(pending_commits)} 次提交"
                self.notifier.notify(title, message)

            if not all_changed_files:
                print("[分析] 没有文件变更")
                if last_commit_info:
                    self.monitor.confirm_commit(last_commit_info.hash)
                return

            print(f"[分析] 正在分析 {len(set(all_changed_files))} 个唯一文件...")

            try:
                report = self.analyzer.analyze_files(all_changed_files, commit_count=len(pending_commits))
                report_text = self.analyzer.format_report(report)

                self._save_to_history(report, last_commit_info, pending_commits)

                score = self.scorer.calculate_overall_score(report)
                grade = self.scorer.get_score_grade(score)

                notification_title = f"{NOTIFICATION_TITLE} - {report.total_files} 个文件"

                if report.files_with_issues > 0:
                    notification_message = f"发现 {report.files_with_issues} 个文件存在问题，评分: {score:.1f} ({grade})"
                else:
                    notification_message = f"所有文件检查通过！评分: {score:.1f} ({grade})"

                self.notifier.show_analysis_report(notification_title, report_text)

            except Exception as e:
                print(f"[分析] 分析过程出错: {e}")
                self.notifier.notify("分析错误", f"分析过程中发生错误: {e}")

            if last_commit_info:
                self.monitor.confirm_commit(last_commit_info.hash)

        finally:
            self._is_processing = False

    def on_new_commit(self, commit_data: dict):
        try:
            commit_hash = commit_data.get("new_commit", "")
            commit_info = commit_data.get("commit_info")
            changed_files = commit_data.get("changed_files", [])

            if not commit_hash or not commit_info:
                return

            pending = PendingCommit(
                commit_hash=commit_hash,
                commit_info=commit_info,
                changed_files=changed_files,
            )

            self.queue.enqueue(pending)

            queue_size = self.queue.size()
            if queue_size >= 5:
                print(f"[队列] 队列大小达到 {queue_size}，立即刷新...")
                self._flush_queue(force=True)
            else:
                self._flush_queue()

        except BrokenPipeError:
            print("[错误] 通信管道破裂，正在清理...")
            self._handle_pipe_broken()
        except Exception as e:
            print(f"[错误] 处理提交时出错: {e}")

    def _handle_pipe_broken(self):
        print("[恢复] 检测到管道破裂，尝试恢复...")

        try:
            sys.stdout.flush()
        except Exception:
            pass

        try:
            if self._is_processing:
                time.sleep(1)
                return

            self._flush_queue(force=True)
        except Exception as e:
            print(f"[恢复] 恢复失败: {e}")

    def run_once(self):
        print("[主程序] 执行一次检查...")
        try:
            result = self.monitor.check_new_commit()
            if result:
                self.on_new_commit(result)
                self._flush_queue(force=True)
            else:
                print("[主程序] 没有检测到新的提交")
        except BrokenPipeError:
            print("[错误] 管道破裂，尝试重新运行...")
            self._handle_pipe_broken()

    def show_history(self):
        try:
            from trend_chart import show_trend_chart
            show_trend_chart()
        except Exception as e:
            print(f"[趋势图] 显示趋势图失败: {e}")
            self._print_history_summary()

    def _print_history_summary(self):
        history = self.db.get_latest(10)
        if not history:
            print("[历史] 暂无历史数据")
            return

        print("\n" + "=" * 60)
        print("最近的分析历史:")
        print("=" * 60)

        for record in history:
            grade = self.scorer.get_score_grade(record.score)
            print(f"  {record.date} | {record.score:.1f} ({grade}) | "
                  f"注释比例: {record.overall_comment_ratio:.1%} | "
                  f"关键词: {record.keyword_count}")

        print("=" * 60)

    def run_watch(self):
        print("=" * 60)
        print("代码注释规范检查工具")
        print("=" * 60)
        print(f"监控仓库: {REPO_PATH}")
        print(f"防抖延迟: {DEBOUNCE_DELAY_SECONDS} 秒")
        print(f"批量刷新间隔: {BATCH_FLUSH_INTERVAL} 秒")
        print("命令:")
        print("  - 输入 'history' 查看历史趋势图")
        print("  - 输入 'summary' 查看历史摘要")
        print("  - 输入 'quit' 退出程序")
        print("按 Ctrl+C 退出")
        print("=" * 60)

        command_thread = threading.Thread(target=self._command_listener, daemon=True)
        command_thread.start()

        flush_thread = threading.Thread(target=self._periodic_flush, daemon=True)
        flush_thread.start()

        try:
            self.monitor.watch(self.on_new_commit)
        except KeyboardInterrupt:
            print("\n[主程序] 检测到键盘中断")
        finally:
            self._flush_queue(force=True)
            self.db.cleanup_old_records()

    def _command_listener(self):
        while self.running:
            try:
                command = input().strip().lower()
                if command in ["history", "h", "趋势"]:
                    self.show_history()
                elif command in ["summary", "s", "摘要"]:
                    self._print_history_summary()
                elif command in ["quit", "q", "exit", "退出"]:
                    print("[主程序] 正在退出...")
                    self.running = False
                    self._flush_queue(force=True)
                    os.kill(os.getpid(), signal.SIGINT)
            except EOFError:
                break
            except Exception as e:
                print(f"[命令] 处理命令出错: {e}")

    def _periodic_flush(self):
        while self.running:
            try:
                time.sleep(BATCH_FLUSH_INTERVAL)
                if self.queue.size() > 0:
                    print(f"[队列] 定期刷新，队列大小: {self.queue.size()}")
                    self._flush_queue(force=True)
            except Exception as e:
                print(f"[定期刷新] 出错: {e}")


def main():
    checker = CommentChecker()

    if len(sys.argv) > 1:
        if sys.argv[1] == "--once":
            checker.run_once()
        elif sys.argv[1] == "--history":
            checker.show_history()
        elif sys.argv[1] == "--summary":
            checker._print_history_summary()
        else:
            checker.run_watch()
    else:
        checker.run_watch()


if __name__ == "__main__":
    main()
