name: crypto-digest-hourly

on:
  schedule:
    - cron: "0 * * * *"   # 每小时运行一次（UTC 时间）
  workflow_dispatch:      # 允许在 Actions 页面手动运行

jobs:
  run-digest:
    runs-on: ubuntu-latest
    steps:
      - name: 检出代码
        uses: actions/checkout@v4

      - name: 设置 Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: 安装依赖
        run: |
          python -m pip install --upgrade pip
          pip install requests feedparser

      - name: 运行脚本并推送
        env:
          PUSHPLUS_TOKEN: ${{ secrets.PUSHPLUS_TOKEN }}   # 在 仓库 设置→Secrets→Actions 里添加
        run: |
          python digest.py
