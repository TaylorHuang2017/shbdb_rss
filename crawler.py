"""
上海本地宝焦点资讯爬虫

爬取 https://sh.bendibao.com/ 首页的焦点资讯板块，
提取新闻标题、详情链接和发布时间。
"""

import json
import re
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# 目标URL
TARGET_URL = "https://sh.bendibao.com/"

# 请求头，模拟浏览器
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# 输出文件路径
OUTPUT_DIR = Path(__file__).parent / "data"
OUTPUT_FILE = OUTPUT_DIR / "news_items.json"


def extract_date_from_url(url: str) -> str:
    """
    从URL中提取日期信息。

    URL格式示例: http://sh.bendibao.com/tour/2026629/307181.shtm
    日期部分: 2026629 -> 2026-06-29

    Args:
        url: 新闻详情链接

    Returns:
        格式化后的日期字符串 (YYYY-MM-DD)，无法解析时返回空字符串
    """
    match = re.search(r"/(\d{7,8})/", url)
    if match:
        date_str = match.group(1)
        year = date_str[:4]
        rest = date_str[4:]
        if len(rest) == 3:
            # 7位格式: YYYY + M + DD (e.g., 2026630 -> 2026-6-30)
            month = rest[0]
            day = rest[1:]
        else:
            # 8位格式: YYYY + MM + DD (e.g., 20261230 -> 2026-12-30)
            month = rest[:2]
            day = rest[2:]
        return f"{year}-{int(month):02d}-{int(day):02d}"
    return ""


def fetch_page(url: str) -> str:
    """
    获取网页HTML内容。

    Args:
        url: 目标网页URL

    Returns:
        网页HTML文本

    Raises:
        requests.RequestException: 请求失败时抛出异常
    """
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    response.encoding = response.apparent_encoding
    return response.text


def parse_focus_news(html: str) -> list[dict]:
    """
    解析焦点资讯板块，提取新闻条目。

    页面结构分析：
    - "### 焦点资讯" 标题后跟随新闻列表
    - 每条新闻格式: - [标题](链接)
    - 部分新闻有详细格式: ##### 标题 + 描述 + 日期

    Args:
        html: 网页HTML内容

    Returns:
        新闻条目列表，每个条目包含 title, link, pub_date 字段
    """
    soup = BeautifulSoup(html, "lxml")
    news_items = []
    seen_titles = set()

    # 获取页面文本，定位"焦点资讯"区域
    body = soup.body
    if not body:
        return news_items

    # 方法：查找焦点资讯标题元素，然后收集后续链接
    focus_section = None
    for tag in body.find_all(["h3", "h4", "div", "span", "strong", "p"]):
        text = tag.get_text(strip=True)
        if "焦点资讯" in text and len(text) < 20:
            focus_section = tag
            break

    if not focus_section:
        # 备用：通过文本内容定位
        all_text = body.get_text("\n", strip=True)
        focus_idx = all_text.find("焦点资讯")
        if focus_idx == -1:
            return news_items

    # 收集焦点资讯区域的链接
    # 策略：从焦点资讯标题开始，遍历后续元素，收集符合特征的链接
    if focus_section:
        current = focus_section
        max_elements = 200  # 限制遍历范围

        while current and max_elements > 0:
            max_elements -= 1

            # 查找当前元素内的链接
            for link in current.find_all("a", href=True):
                title = link.get_text(strip=True)
                href = link["href"]

                # 过滤条件
                if (
                    title
                    and href
                    and "bendibao.com" in href
                    and len(title) > 6
                    and title not in seen_titles
                    and not any(
                        keyword in title
                        for keyword in [
                            "更多", "推荐", "资讯", "新政", "交通",
                            "提醒", "旅游", "房产", "活动", "教育",
                            "招聘", "油价", "拍牌", "九价", "疫情",
                            "民生", "上海生活", "国内新闻", "新政发布",
                        ]
                    )
                ):
                    pub_date = extract_date_from_url(href)

                    # 确保链接是完整URL
                    if href.startswith("/"):
                        href = "https://sh.bendibao.com" + href
                    elif not href.startswith("http"):
                        href = "https://sh.bendibao.com/" + href

                    news_items.append({
                        "title": title,
                        "link": href,
                        "pub_date": pub_date or datetime.now().strftime("%Y-%m-%d"),
                    })
                    seen_titles.add(title)

            # 移动到下一个元素
            next_elem = current.find_next()
            if next_elem:
                current = next_elem
            else:
                break

            # 如果遇到了下一个明显的板块标题，停止收集
            text = current.get_text(strip=True)
            if text and len(text) < 10 and any(
                keyword in text
                for keyword in ["今日关注", "便民指南", "上海展会", "上海玩乐", "上海教育"]
            ):
                break

    # 如果收集到的新闻太少，使用备用方法
    if len(news_items) < 5:
        news_items = []
        seen_titles = set()

        # 查找所有包含日期文本的li元素（详细格式的新闻）
        for li in body.find_all("li"):
            # 查找 ##### 格式的标题
            heading = li.find(["h5", "strong"])
            if not heading:
                continue

            link = heading.find("a", href=True)
            if not link:
                continue

            title = link.get_text(strip=True)
            href = link["href"]

            # 查找日期文本
            date_text = ""
            for text_node in li.find_all(text=True):
                date_match = re.search(r"\d{4}-\d{2}-\d{2}", text_node)
                if date_match:
                    date_text = date_match.group()
                    break

            if (
                title
                and href
                and "bendibao.com" in href
                and len(title) > 6
                and title not in seen_titles
            ):
                if href.startswith("/"):
                    href = "https://sh.bendibao.com" + href
                elif not href.startswith("http"):
                    href = "https://sh.bendibao.com/" + href

                pub_date = date_text or extract_date_from_url(href) or datetime.now().strftime("%Y-%m-%d")

                news_items.append({
                    "title": title,
                    "link": href,
                    "pub_date": pub_date,
                })
                seen_titles.add(title)

            if len(news_items) >= 50:
                break

    return news_items


def save_news_items(items: list[dict]) -> Path:
    """
    保存新闻条目到JSON文件。

    Args:
        items: 新闻条目列表

    Returns:
        输出文件路径
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    data = {
        "crawl_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": TARGET_URL,
        "count": len(items),
        "items": items,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return OUTPUT_FILE


def main():
    """主函数：执行爬取流程。"""
    print(f"开始爬取: {TARGET_URL}")

    try:
        html = fetch_page(TARGET_URL)
        print(f"页面获取成功，HTML长度: {len(html)}")

        items = parse_focus_news(html)
        print(f"解析到 {len(items)} 条焦点资讯")

        if items:
            output_path = save_news_items(items)
            print(f"数据已保存到: {output_path}")

            # 打印前5条预览
            print("\n--- 前5条新闻预览 ---")
            for item in items[:5]:
                print(f"  [{item['pub_date']}] {item['title']}")
                print(f"    链接: {item['link']}")
        else:
            print("未解析到任何新闻条目，请检查页面结构是否变化")

    except requests.RequestException as e:
        print(f"请求失败: {e}")
        raise
    except Exception as e:
        print(f"爬取过程出错: {e}")
        raise


if __name__ == "__main__":
    main()
