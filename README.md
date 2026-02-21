# 串口数据实时绘图软件（Python + PyQt6 + PyQtGraph）

一个简洁美观的桌面小工具，用于串口浮点数据的实时滚动绘图。

## 功能

- 可选择系统可用串口
- 可选择常见波特率
- 接收串口文本数据（每行一个浮点数）
- 实时滚动绘图（可设置窗口点数）
- 深色主题 UI

## 安装

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 运行

```bash
python main.py
```

## 数据格式

串口发送端应按“每行一个浮点数”发送，例如：

```text
0.12
0.24
-1.02
3.14159
```

非浮点行会自动忽略。

## 使用说明

1. 点击“刷新串口”加载当前可用设备。
2. 选择串口和波特率。
3. 点击“连接”开始接收并绘图。
4. 可通过“滚动窗口点数”调整曲线显示长度。
5. 点击“清空曲线”清除当前数据。
