#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WiFi监控GUI应用程序
整合监控、查看、重置等所有功能
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import json
import subprocess
import threading
import time
from pathlib import Path
from datetime import datetime
import shutil


class WiFiMonitorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("WiFi连接监控系统")
        self.root.geometry("950x750")
        self.root.resizable(True, True)

        # 监控状态变量
        self.monitoring = False
        self.monitor_thread = None
        self.last_check_time = None
        self.last_check_status = None
        self.check_count = 0

        # 文件路径
        self.data_file = Path('wifi_data.json')
        self.log_file = Path('wifi_monitor.log')

        # 设置样式
        self.setup_styles()

        # 创建界面
        self.create_widgets()

        # 加载数据
        self.load_data()

        # 启动状态更新动画
        self.animate_status()

    def setup_styles(self):
        """设置界面样式"""
        style = ttk.Style()
        style.theme_use('clam')

        # 按钮样式
        style.configure('Action.TButton', font=('Microsoft YaHei', 10))
        style.configure('Start.TButton', font=('Microsoft YaHei', 11, 'bold'))
        style.configure('Stop.TButton', font=('Microsoft YaHei', 11, 'bold'))

        # 标签样式
        style.configure('Header.TLabel', font=('Microsoft YaHei', 12, 'bold'))
        style.configure('Info.TLabel', font=('Microsoft YaHei', 9))
        style.configure('Status.TLabel', font=('Microsoft YaHei', 10, 'bold'))

    def create_widgets(self):
        """创建界面组件"""
        # 主容器
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(3, weight=1)

        # ============ 顶部控制区 ============
        control_frame = ttk.LabelFrame(main_frame, text="控制面板", padding="10")
        control_frame.grid(row=0, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))

        # 监控按钮
        self.start_btn = ttk.Button(control_frame, text="▶ 启动监控", command=self.toggle_monitoring, style='Start.TButton')
        self.start_btn.grid(row=0, column=0, padx=5, pady=5)

        # 刷新按钮
        ttk.Button(control_frame, text="🔄 刷新数据", command=self.load_data, style='Action.TButton').grid(row=0, column=1, padx=5, pady=5)

        # 重置按钮
        ttk.Button(control_frame, text="🗑️ 重置数据", command=self.reset_data, style='Action.TButton').grid(row=0, column=2, padx=5, pady=5)

        # ============ 运行状态区 ============
        status_frame = ttk.LabelFrame(main_frame, text="运行状态", padding="10")
        status_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))

        # 创建状态显示区域
        status_container = ttk.Frame(status_frame)
        status_container.pack(fill=tk.X)

        # 状态指示灯
        self.status_indicator = tk.Canvas(status_container, width=20, height=20, bg='white', highlightthickness=0)
        self.status_indicator.grid(row=0, column=0, padx=10)
        self.status_light = self.status_indicator.create_oval(2, 2, 18, 18, fill='gray')

        # 状态文本
        self.status_text = tk.StringVar(value="未启动")
        status_label = ttk.Label(status_container, textvariable=self.status_text, style='Status.TLabel')
        status_label.grid(row=0, column=1, padx=10)

        # 最后检测时间
        self.last_check_label = ttk.Label(status_container, text="最后检测: -", font=('Microsoft YaHei', 9))
        self.last_check_label.grid(row=0, column=2, padx=20)

        # 检测计数
        self.check_count_label = ttk.Label(status_container, text="检测次数: 0", font=('Microsoft YaHei', 9))
        self.check_count_label.grid(row=0, column=3, padx=20)

        # 当前连接状态
        self.connection_status = tk.StringVar(value="连接状态: 未知")
        conn_label = ttk.Label(status_container, textvariable=self.connection_status, font=('Microsoft YaHei', 9))
        conn_label.grid(row=0, column=4, padx=20)

        # ============ 统计数据区 ============
        stats_frame = ttk.LabelFrame(main_frame, text="统计数据", padding="10")
        stats_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))

        # 创建统计卡片
        self.create_stat_cards(stats_frame)

        # ============ 左侧事件列表 ============
        left_frame = ttk.LabelFrame(main_frame, text="事件记录（最近50条）", padding="10")
        left_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        left_frame.columnconfigure(0, weight=1)
        left_frame.rowconfigure(0, weight=1)

        # 事件列表
        self.events_text = scrolledtext.ScrolledText(left_frame, wrap=tk.WORD, height=20, font=('Consolas', 9))
        self.events_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # ============ 右侧日志和配置 ============
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=3, column=2, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 实时日志
        log_frame = ttk.LabelFrame(right_frame, text="实时日志", padding="10")
        log_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, height=18, font=('Consolas', 8), state='disabled')
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 配置信息
        config_frame = ttk.LabelFrame(right_frame, text="配置信息", padding="10")
        config_frame.grid(row=1, column=0, sticky=(tk.W, tk.E))

        self.config_label = ttk.Label(config_frame, text="", justify=tk.LEFT)
        self.config_label.pack(anchor=tk.W)

        self.load_config()

    def create_stat_cards(self, parent):
        """创建统计卡片"""
        stats = [
            ("总断连次数", "total_disconnects", "次"),
            ("总断连时长", "total_duration", "分钟"),
            ("平均断连时长", "avg_duration", "秒"),
            ("最长断连时长", "max_duration", "秒")
        ]

        self.stat_vars = {}

        for i, (label, var_name, unit) in enumerate(stats):
            frame = ttk.Frame(parent)
            frame.grid(row=0, column=i, padx=10, pady=5)

            ttk.Label(frame, text=label, font=('Microsoft YaHei', 9)).pack()

            var = tk.StringVar(value="-")
            self.stat_vars[var_name] = var

            value_frame = ttk.Frame(frame)
            value_frame.pack()

            ttk.Label(value_frame, textvariable=var, font=('Microsoft YaHei', 16, 'bold')).pack(side=tk.LEFT)
            ttk.Label(value_frame, text=unit, font=('Microsoft YaHei', 10)).pack(side=tk.LEFT, padx=(5, 0))

    def load_config(self):
        """加载配置信息"""
        try:
            with open('config.json', 'r', encoding='utf-8') as f:
                config = json.load(f)

            config_text = f"检测间隔: {config.get('check_interval', 5)} 秒\n"
            config_text += f"Ping目标: {config.get('ping_target', '8.8.8.8')}\n"
            config_text += f"数据文件: {config.get('data_file', 'wifi_data.json')}"

            self.config_label.config(text=config_text)
        except:
            self.config_label.config(text="配置加载失败")

    def load_data(self):
        """加载数据并更新显示"""
        if not self.data_file.exists():
            self.events_text.delete(1.0, tk.END)
            self.events_text.insert(tk.END, "暂无数据，请启动监控")
            return

        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 更新统计
            self.update_stats(data)

            # 更新事件列表
            self.update_events(data)

        except Exception as e:
            self.events_text.delete(1.0, tk.END)
            self.events_text.insert(tk.END, f"加载数据失败: {e}")

    def update_stats(self, data):
        """更新统计数据"""
        stats = data.get('stats', {})

        total_disconnects = 0
        total_duration = 0
        max_duration = 0

        for date, day_stats in stats.items():
            total_disconnects += day_stats.get('disconnect_count', 0)
            total_duration += day_stats.get('total_duration', 0)
            max_duration = max(max_duration, day_stats.get('max_duration', 0))

        avg_duration = total_duration / total_disconnects if total_disconnects > 0 else 0

        self.stat_vars['total_disconnects'].set(str(total_disconnects))
        self.stat_vars['total_duration'].set(f"{total_duration / 60:.1f}")
        self.stat_vars['avg_duration'].set(f"{avg_duration:.1f}")
        self.stat_vars['max_duration'].set(f"{max_duration:.1f}")

    def update_events(self, data):
        """更新事件列表"""
        events = data.get('events', [])

        self.events_text.delete(1.0, tk.END)

        if not events:
            self.events_text.insert(tk.END, "暂无事件记录")
            return

        # 显示最近50条事件（倒序）
        for event in reversed(events[-50:]):
            event_type = "⚠️ 断连" if event['type'] == 'disconnect' else "✅ 恢复"
            time_str = event.get('time', '')
            duration = ""

            if 'duration' in event and event['duration']:
                minutes = int(event['duration'] // 60)
                seconds = int(event['duration'] % 60)
                duration = f"  持续: {minutes}分{seconds}秒"

            line = f"{event_type}  {time_str}{duration}\n"
            self.events_text.insert(tk.END, line)

    def toggle_monitoring(self):
        """切换监控状态"""
        if not self.monitoring:
            self.start_monitoring()
        else:
            self.stop_monitoring()

    def start_monitoring(self):
        """启动监控"""
        self.monitoring = True
        self.check_count = 0
        self.start_btn.config(text="⏸ 停止监控")
        self.status_text.set("监控中...")
        self.update_status_light('green', True)

        # 在新线程中运行监控
        self.monitor_thread = threading.Thread(target=self.run_monitor, daemon=True)
        self.monitor_thread.start()

        self.log("=== 监控已启动 ===")

    def stop_monitoring(self):
        """停止监控"""
        self.monitoring = False
        self.start_btn.config(text="▶ 启动监控")
        self.status_text.set("已停止")
        self.connection_status.set("连接状态: -")
        self.update_status_light('red', False)
        self.log("=== 监控已停止 ===")

    def run_monitor(self):
        """运行监控循环"""
        check_interval = 5
        ping_target = "192.168.50.1"

        try:
            with open('config.json', 'r', encoding='utf-8') as f:
                config = json.load(f)
                check_interval = config.get('check_interval', 5)
                ping_target = config.get('ping_target', '192.168.50.1')
        except:
            pass

        is_connected = self.check_connection(ping_target)
        self.update_check_info(is_connected)

        while self.monitoring:
            try:
                # 更新状态为"正在检测..."
                self.root.after(0, lambda: self.status_text.set("正在检测..."))

                current_status = self.check_connection(ping_target)

                # 更新检测信息
                self.check_count += 1
                self.update_check_info(current_status)

                if is_connected and not current_status:
                    self.record_disconnect()
                    is_connected = False
                elif not is_connected and current_status:
                    self.record_reconnect()
                    is_connected = True

                # 更新状态回"监控中..."
                self.root.after(0, lambda: self.status_text.set("监控中..."))

                time.sleep(check_interval)

            except Exception as e:
                self.log(f"监控出错: {e}")
                time.sleep(check_interval)

    def check_connection(self, target):
        """检查网络连接"""
        try:
            result = subprocess.run(
                ['ping', '-n', '1', '-w', '2000', target],
                capture_output=True,
                timeout=3
            )
            return result.returncode == 0
        except:
            return False

    def update_check_info(self, connected):
        """更新检测信息"""
        self.last_check_time = datetime.now().strftime('%H:%M:%S')
        self.last_check_status = connected

        status_str = "✅ 已连接" if connected else "⚠️ 断连"
        conn_text = f"连接状态: {status_str}"

        self.root.after(0, lambda: self.last_check_label.config(text=f"最后检测: {self.last_check_time}"))
        self.root.after(0, lambda: self.check_count_label.config(text=f"检测次数: {self.check_count}"))
        self.root.after(0, lambda: self.connection_status.set(conn_text))

    def update_status_light(self, color, animate):
        """更新状态指示灯"""
        colors = {
            'gray': '#808080',
            'green': '#4CAF50',
            'red': '#f44336',
            'yellow': '#FFC107'
        }
        self.status_indicator.itemconfig(self.status_light, fill=colors.get(color, 'gray'))

    def animate_status(self):
        """状态灯动画"""
        if self.monitoring:
            # 绿色闪烁动画
            current_color = self.status_indicator.itemcget(self.status_light, 'fill')
            if current_color == '#4CAF50':
                self.status_indicator.itemconfig(self.status_light, fill='#66BB6A')
            else:
                self.status_indicator.itemconfig(self.status_light, fill='#4CAF50')

        # 每500ms更新一次动画
        self.root.after(500, self.animate_status)

    def record_disconnect(self):
        """记录断连事件"""
        now = datetime.now()
        self.log(f"⚠️ WiFi断连 ({now.strftime('%H:%M:%S')})")
        self.update_status_light('yellow', False)

        # 保存到数据文件
        self.save_event('disconnect', now)

    def record_reconnect(self):
        """记录恢复事件"""
        now = datetime.now()
        self.log(f"✅ WiFi恢复 ({now.strftime('%H:%M:%S')})")
        self.update_status_light('green', True)

        # 保存到数据文件
        self.save_event('reconnect', now)

        # 刷新数据显示
        self.root.after(0, self.load_data)

    def save_event(self, event_type, event_time):
        """保存事件到数据文件"""
        try:
            # 加载现有数据
            if self.data_file.exists():
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            else:
                data = {'events': [], 'stats': {}}

            # 添加新事件
            event = {
                'type': event_type,
                'time': event_time.strftime('%Y-%m-%d %H:%M:%S'),
                'timestamp': event_time.timestamp(),
                'date': event_time.strftime('%Y-%m-%d')
            }

            data['events'].append(event)

            # 保存数据
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        except Exception as e:
            self.log(f"保存事件失败: {e}")

    def reset_data(self):
        """重置数据"""
        if not messagebox.askyesno("确认重置", "确定要重置所有数据吗？\n当前数据将自动备份。"):
            return

        try:
            # 备份当前数据
            if self.data_file.exists():
                backup_dir = Path('backup')
                backup_dir.mkdir(exist_ok=True)

                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_file = backup_dir / f'wifi_data_backup_{timestamp}.json'

                shutil.copy(self.data_file, backup_file)
                self.log(f"已备份数据到: {backup_file.name}")

            # 清空数据
            empty_data = {'events': [], 'stats': {}}

            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(empty_data, f, ensure_ascii=False, indent=2)

            self.load_data()
            self.log("=== 数据已重置 ===")
            messagebox.showinfo("成功", "数据已重置，监控将从零开始")

        except Exception as e:
            self.log(f"重置失败: {e}")
            messagebox.showerror("错误", f"重置失败: {e}")

    def log(self, message):
        """添加日志"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        log_message = f"[{timestamp}] {message}\n"

        self.log_text.config(state='normal')
        self.log_text.insert(tk.END, log_message)
        self.log_text.see(tk.END)
        self.log_text.config(state='disabled')


def main():
    """主函数"""
    root = tk.Tk()
    app = WiFiMonitorGUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()
