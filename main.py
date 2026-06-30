"""
主程序入口 - 完整流程

执行完整的爬取、RSS生成和上传流程。
"""

import sys
from pathlib import Path

# 添加当前目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from crawler import main as crawl_main
from generate_rss import main as rss_main
from upload_blob import main as upload_main


def main():
    """执行完整流程：爬取 -> 生成RSS -> 上传。"""
    print("=" * 60)
    print("上海本地宝焦点资讯RSS生成器")
    print("=" * 60)

    # 步骤1: 爬取数据
    print("\n[步骤1/3] 爬取焦点资讯...")
    try:
        crawl_main()
    except Exception as e:
        print(f"爬取失败: {e}")
        sys.exit(1)

    # 步骤2: 生成RSS
    print("\n[步骤2/3] 生成RSS feed...")
    try:
        rss_main()
    except Exception as e:
        print(f"RSS生成失败: {e}")
        sys.exit(1)

    # 步骤3: 上传到Azure Blob Storage
    print("\n[步骤3/3] 上传到Azure Blob Storage...")
    try:
        upload_main()
    except Exception as e:
        print(f"上传失败: {e}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("流程完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
