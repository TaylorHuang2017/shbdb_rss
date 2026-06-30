"""
RSS生成器 - 增量合并模式

读取爬取的新闻JSON数据，与已有的RSS feed进行增量合并，
生成最终的RSS XML文件。
"""

import json
import re
from datetime import datetime
from pathlib import Path

# 文件路径
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
NEWS_FILE = DATA_DIR / "news_items.json"
RSS_FILE = DATA_DIR / "shbdb_focus.rss"
SEEN_FILE = DATA_DIR / "seen_items.json"

# RSS频道配置
RSS_CONFIG = {
    "title": "上海本地宝焦点资讯",
    "link": "https://sh.bendibao.com/",
    "description": "上海本地宝首页焦点资讯RSS订阅",
    "language": "zh-CN",
    "category": "News",
}


def load_seen_items() -> set:
    """
    加载已处理的新闻链接集合。

    Returns:
        已处理新闻链接的集合
    """
    if SEEN_FILE.exists():
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data.get("seen_links", []))
    return set()


def save_seen_items(seen: set) -> None:
    """
    保存已处理的新闻链接集合。

    Args:
        seen: 已处理新闻链接的集合
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "updated_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(seen),
        "seen_links": sorted(list(seen)),
    }
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_existing_rss_items() -> list[dict]:
    """
    加载已有RSS文件中的新闻条目。

    Returns:
        已有新闻条目列表
    """
    if not RSS_FILE.exists():
        return []

    items = []
    try:
        with open(RSS_FILE, "r", encoding="utf-8") as f:
            content = f.read()

        # 简单XML解析，提取item
        import re

        item_pattern = re.compile(
            r"<item>.*?<title><!\[CDATA\[(.*?)\]\]></title>.*?"
            r"<link>(.*?)</link>.*?"
            r"<pubDate>(.*?)</pubDate>.*?"
            r"</item>",
            re.DOTALL,
        )

        for match in item_pattern.finditer(content):
            items.append({
                "title": match.group(1),
                "link": match.group(2),
                "pub_date": match.group(3),
            })
    except Exception:
        pass

    return items


def merge_items(existing: list[dict], new_items: list[dict]) -> list[dict]:
    """
    增量合并新闻条目，去重并按发布时间排序。

    Args:
        existing: 已有的新闻条目列表
        new_items: 新爬取的新闻条目列表

    Returns:
        合并后的新闻条目列表（按发布时间降序）
    """
    seen_links = {item["link"] for item in existing}
    merged = list(existing)

    for item in new_items:
        if item["link"] not in seen_links:
            merged.append(item)
            seen_links.add(item["link"])

    # 按发布时间降序排序
    merged.sort(key=lambda x: x.get("pub_date", ""), reverse=True)

    # 保留最近100条
    return merged[:100]


def _escape_xml(text: str) -> str:
    """
    转义XML特殊字符（但保留CDATA内容）。

    Args:
        text: 原始文本

    Returns:
        转义后的文本
    """
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def generate_rss_xml(items: list[dict]) -> str:
    """
    生成RSS XML内容。

    使用字符串拼接方式生成，以正确处理CDATA段落。

    Args:
        items: 新闻条目列表

    Returns:
        RSS XML字符串
    """
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0">',
        '  <channel>',
        f'    <title>{_escape_xml(RSS_CONFIG["title"])}</title>',
        f'    <link>{_escape_xml(RSS_CONFIG["link"])}</link>',
        f'    <description>{_escape_xml(RSS_CONFIG["description"])}</description>',
        f'    <language>{RSS_CONFIG["language"]}</language>',
        f'    <category>{RSS_CONFIG["category"]}</category>',
        f'    <lastBuildDate>{datetime.now().strftime("%a, %d %b %Y %H:%M:%S +0800")}</lastBuildDate>',
        '    <generator>shbdb-rss-crawler</generator>',
    ]

    for item in items:
        # 格式化pubDate为RSS标准格式
        pub_date = item.get("pub_date", "")
        if pub_date:
            try:
                dt = datetime.strptime(pub_date, "%Y-%m-%d")
                rss_date = dt.strftime("%a, %d %b %Y 00:00:00 +0800")
            except ValueError:
                rss_date = pub_date
        else:
            rss_date = datetime.now().strftime("%a, %d %b %Y %H:%M:%S +0800")

        title = _escape_xml(item["title"])
        link = _escape_xml(item["link"])

        lines.extend([
            '    <item>',
            f'      <title><![CDATA[{title}]]></title>',
            f'      <link>{link}</link>',
            f'      <guid>{link}</guid>',
            f'      <pubDate>{rss_date}</pubDate>',
            f'      <description><![CDATA[{title}]]></description>',
            '    </item>',
        ])

    lines.extend([
        '  </channel>',
        '</rss>',
    ])

    return "\n".join(lines)


def main():
    """主函数：执行RSS生成流程。"""
    print("开始生成RSS feed...")

    # 加载已有数据
    existing_items = load_existing_rss_items()
    print(f"已有RSS条目: {len(existing_items)}")

    # 加载新爬取的数据
    if not NEWS_FILE.exists():
        print(f"新闻数据文件不存在: {NEWS_FILE}")
        print("请先运行 crawler.py 爬取数据")
        return

    with open(NEWS_FILE, "r", encoding="utf-8") as f:
        news_data = json.load(f)

    new_items = news_data.get("items", [])
    print(f"新爬取条目: {len(new_items)}")

    # 增量合并
    merged_items = merge_items(existing_items, new_items)
    print(f"合并后条目: {len(merged_items)}")

    # 生成RSS XML
    rss_xml = generate_rss_xml(merged_items)

    # 保存RSS文件
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(RSS_FILE, "w", encoding="utf-8") as f:
        f.write(rss_xml)
    print(f"RSS文件已保存: {RSS_FILE}")

    # 更新已处理集合
    seen_links = {item["link"] for item in merged_items}
    save_seen_items(seen_links)
    print(f"已处理链接数: {len(seen_links)}")

    # 打印前3条预览
    print("\n--- RSS前3条预览 ---")
    for item in merged_items[:3]:
        print(f"  [{item['pub_date']}] {item['title']}")


if __name__ == "__main__":
    main()
