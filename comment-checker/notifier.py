import subprocess
import platform
import sys


class Notifier:
    def __init__(self):
        self.system = platform.system()

    def notify(self, title: str, message: str):
        print(f"\n[通知 - {title}")
        print(message)
        print("-" * 60)

        self._desktop_notify(title, message)

    def _desktop_notify(self, title: str, message: str):
        try:
            if self.system == "Darwin":
                self._notify_macos(title, message)
            elif self.system == "Linux":
                self._notify_linux(title, message)
            elif self.system == "Windows":
                self._notify_windows(title, message)
        except Exception as e:
            print(f"[Notifier] 桌面通知失败: {e}")

    def _notify_macos(self, title: str, message: str):
        safe_title = title.replace('"', '\\"')
        safe_message = message.replace('"', '\\"')

        script = f'display notification "{safe_message}" with title "{safe_title}"'

        subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            timeout=5,
        )

    def _notify_linux(self, title: str, message: str):
        try:
            subprocess.run(
                ["notify-send", title, message],
                capture_output=True,
                timeout=5,
            )
        except FileNotFoundError:
            print(f"[Notifier] 请安装 notify-send: sudo apt-get install libnotify-bin")

    def _notify_windows(self, title: str, message: str):
        try:
            import win10toast

            toaster = win10toast.ToastNotifier()
            toaster.show_toast(title, message, duration=5)
        except ImportError:
            print(f"[Notifier] 请安装 win10toast: pip install win10toast")

    def show_analysis_report(self, title: str, report_text: str):
        print(report_text)
        self._desktop_notify(title, "代码注释检查完成，请查看终端输出")
