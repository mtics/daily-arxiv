import fnmatch
import re
from datetime import datetime, timezone, timedelta, date
import os
import logging
import arxiv
import matplotlib.pyplot as plt
import requests
from bs4 import BeautifulSoup
from wordcloud import WordCloud
import os.path
import time
from typing import List, Dict, Optional, Union
from functools import wraps

from tools import private, constant
from tools.paper import Paper
from tools.wechat import Wechat
from tools.constant import EN_CN


def log_exceptions(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logging.error(f"Error in {func.__name__}: {str(e)}", exc_info=True)
            raise

    return wrapper


@log_exceptions
def delete_file(file_path: str) -> None:
    """
    删除指定路径的文件

    Args:
        file_path (str): 要删除的文件的路径
    """
    if os.path.exists(file_path):
        os.remove(file_path)
        logging.info(f"File {file_path} has been deleted.")
    else:
        logging.warning(f"File {file_path} does not exist.")


@log_exceptions
def search_papers(
    query_key: str,
    keyword_list: Optional[List[str]] = None,
    translated: bool = False,
    max_results: int = 150,
) -> List[Paper]:
    """
    从arxiv.org搜索最近一周发表的论文

    Args:
        query_key (str): 搜索关键词
        keyword_list (List[str], optional): 用于过滤结果的关键词列表
        translated (bool, optional): 是否翻译论文
        max_results (int, optional): 最大返回结果数

    Returns:
        List[Paper]: 符合条件的Paper对象列表
    """
    start_time, end_time = calculate_date_range()
    logging.info(f"Searching arxiv.org for {query_key} with max_results={max_results}")

    try:
        search = arxiv.Search(
            query=query_key,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )
    except Exception as e:
        logging.error(f"Failed to create arxiv search: {str(e)}")
        raise

    logging.info("Finished searching, starting filtering process")
    date_filtered_results = filter_by_date(search.results(), start_time, end_time)

    result_list = [
        Paper(result, translated=translated)
        for result in date_filtered_results
        if contains_keywords(result.summary, keyword_list)
    ]

    logging.info(f"Found {len(result_list)} papers for {query_key}")
    return result_list


def filter_by_date(results, start_date, end_date):
    """
    Filter results by date range.

    Parameters:
        results (iterable): The search results to filter.
        start_date (datetime): The start date of the range.
        end_date (datetime): The end date of the range.

    Returns:
        list: Filtered results within the date range.
    """
    return [
        result
        for result in results
        if is_date_in_range(result.published, start_date, end_date)
    ]


def calculate_date_range(need_convert=True):
    """
    Calculate the date range of the previous week.

    Returns:
        tuple: A tuple containing the start date and end date of the previous week.
    """
    today = datetime.now(timezone.utc)
    one_week_ago = today - timedelta(days=7)
    start_of_previous_week = one_week_ago - timedelta(days=one_week_ago.weekday())
    end_of_previous_week = start_of_previous_week + timedelta(days=6)

    if need_convert:
        start_of_previous_week = convert_to_target_timezone(start_of_previous_week)
        end_of_previous_week = convert_to_target_timezone(end_of_previous_week)

    return start_of_previous_week, end_of_previous_week


def convert_to_target_timezone(date):
    """
    Convert the date to the target timezone (UTC+8).

    Parameters:
        date (datetime): The date to convert.

    Returns:
        datetime: The converted date.
    """
    return date.astimezone(timezone(timedelta(hours=8)))


def is_date_in_range(date, start_date, end_date):
    """
    Check whether the date is in the range of start date and end date.

    Parameters:
        date (datetime): The date to check.
        start_date (datetime): The start date of the range.
        end_date (datetime): The end date of the range.

    Returns:
        bool: True if the date is in the range, otherwise False.
    """
    date = convert_to_target_timezone(date)
    return start_date <= date <= end_date


def contains_keywords(text, keywords):
    """
    Check whether the text contains any keyword in the list of keywords.

    Parameters:
        text (str): The text to search within.
        keywords (list): A list of keywords to search for.

    Returns:
        bool: True if any keyword is found in the text, False otherwise.
    """
    if not keywords:
        return True
    return any(keyword in text.lower() for keyword in keywords)


@log_exceptions
def search_and_write(
    keyword_list: Optional[List[str]] = None,
    is_translated: bool = False,
    wc_name: str = "wordcloud.png",
    md_name: str = "result.md",
    save_path: str = "./saves/",
    url: str = "https://arxiv.org/list/cs/new",
) -> Optional[str]:
    """
    从arxiv.org搜索论文并将结果写入Markdown文件和词云

    Args:
        keyword_list (List[str], optional): 用于过滤论文的关键词列表
        is_translated (bool): 是否翻译标题和摘要
        wc_name (str): 词云文件名
        md_name (str): Markdown文件名
        save_path (str): 保存结果的路径
        url (str): arxiv.org的URL

    Returns:
        Optional[str]: 上传到微信的媒体ID，如果失败则返回None
    """
    keyword_list = keyword_list or []
    logging.info(
        f"Starting search with keywords: {keyword_list}, translated: {is_translated}"
    )

    try:
        html_content = fetch_arxiv_html(url)
        keyword_submissions = extract_arxiv_submissions_from_html(
            html_content, keyword_list
        )
        keyword_to_ids = get_submission_ids_by_keyword(keyword_submissions)
    except Exception as e:
        logging.error(f"Failed to fetch and process arxiv HTML: {str(e)}")
        return None

    results = {}
    for keyword, submission_ids in keyword_to_ids.items():
        logging.info(f"Searching papers for keyword: {keyword}")
        try:
            results[keyword] = search_by_id(
                id_list=submission_ids, translated=is_translated
            )
        except Exception as e:
            logging.error(f"Failed to search papers for keyword {keyword}: {str(e)}")
            continue

    today = date.today()
    paths = {
        keyword: os.path.join(
            save_path,
            str(today.year),
            str(today.month),
            today.strftime("%Y-%m-%d"),
            keyword,
        )
        for keyword in keyword_to_ids.keys()
    }

    for path in paths.values():
        os.makedirs(path, exist_ok=True)

    articles = []
    for keyword, result in results.items():
        if not result:
            logging.warning(f"No papers found for keyword: {keyword}")
            continue

        try:
            titles = [paper.title for paper in result]
            wordcloud_path = os.path.join(paths[keyword], wc_name)
            generate_wordcloud(titles, wordcloud_path, constant.REMOVED_WORDS)

            markdown_path = os.path.join(paths[keyword], md_name)
            article = write_article(
                result,
                md_filename=markdown_path,
                field_name=keyword.upper(),
                wc_path=wordcloud_path,
            )
            articles.append(article)
        except Exception as e:
            logging.error(f"Failed to process results for keyword {keyword}: {str(e)}")
            continue

    try:
        wechat = Wechat(appid=private.APPID_WECHAT, secret=private.SECRET_WECHAT)
        media_id = wechat.upload_draft(articles)
        logging.info(f"Successfully uploaded articles. Media ID: {media_id}")
        return media_id
    except Exception as e:
        logging.error(f"Failed to upload articles to WeChat: {str(e)}")
        return None


def search_by_id(id_list, translated=False):
    """
    Search the papers published in the last week on arxiv.org.

    Parameters:
        id_list (list): A list of query ids to search for.
        translated (bool, optional): Whether to translate the papers.

    Returns:
        list: A list of Paper objects matching the criteria.
    """
    start_time, end_time = calculate_date_range()

    logging.info(f"Searching arxiv.org for {id_list} ...")

    search = arxiv.Search(id_list=id_list)

    logging.info("Finished searching, and Start filtering ...")

    # Filter results by date first to reduce the number of items for keyword checking
    results = [result for result in search.results()]

    # Then filter the date-filtered results by keywords
    result_list = [Paper(result, translated=translated) for result in results]

    return result_list


def translator(source, token, target_language="Chinese"):
    """
    调用 ChatGPT API 对输入文本进行翻译。

    参数：
    - api_key: OpenAI API 密钥
    - text: 需要翻译的文本
    - target_language: 目标语言（例如："Chinese", "English"）

    返回：
    - 翻译后的文本
    """
    from openai import OpenAI

    client = OpenAI(api_key=token)

    prompt = (
        f"You are an expert AI in the field of artificial intelligence. "
        f"Please assist the user by translating the given text into {target_language}. "
        f"Additionally, if there is any content in LaTeX format, convert it to Markdown format. "
        f"Ensure the translation retains the original meaning, context, and tone as much as possible, "
        f"and provide the most natural and accurate translation in Markdown format."
    )

    try:
        completion = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": f"Please translate the following text:\n {source}",
                },
            ],
        )

        message = completion.choices[0].message.content

        return message
    except Exception as e:
        logging.info(f"Error occurred: {e}")
        return None


def remove_keywords(input_string, keywords):
    """
    Remove the keywords from the input string using regular expressions.
    :param input_string: The string from which to remove keywords.
    :param keywords: A list of keywords to be removed.
    :return: The input string with keywords removed.
    """
    if not keywords:  # 检查keywords列表是否为空
        return input_string

    # 构建正则表达式，匹配所有关键词的边界
    pattern = r"\b(" + "|".join(map(re.escape, keywords)) + r")\b"

    # 使用re.sub替换所有匹配的关键词为空字符串
    return re.sub(pattern, "", input_string)


def generate_wordcloud(texts, save_path, remove_words=None, image_config=None):
    """
    Generate a word cloud image.
    :param texts: List of text strings to generate word cloud from.
    :param save_path: Path where the word cloud image will be saved.
    :param remove_words: List of words to be removed from the text.
    :param image_config: Dictionary containing image configuration (width, height, background_color).
    :return: None
    """
    # Default image configuration
    default_config = {"width": 900, "height": 383, "background_color": "white"}
    if image_config is not None:
        default_config.update(image_config)

    # Combine all texts into a single string
    combined_text = " ".join(texts).lower()

    # Remove unwanted words
    if remove_words is not None:
        combined_text = remove_keywords(combined_text, remove_words)

    # Create word cloud object
    wordcloud = WordCloud(**default_config).generate(combined_text)

    # Generate word cloud image
    plt.figure(figsize=(16, 9))
    plt.imshow(wordcloud, interpolation="bilinear")
    plt.axis("off")
    plt.tight_layout()

    # Save the word cloud image
    plt.savefig(save_path)
    logging.info(f"Word cloud generated and saved to {save_path}")


def get_submission_ids_by_keyword(keyword_submissions):
    ids = {}
    for keyword, submissions in keyword_submissions.items():
        ids[keyword] = [submission["id"] for submission in submissions]
    return ids


def fetch_arxiv_html(url):
    response = requests.get(url)
    if response.status_code == 200:
        return response.text
    else:
        raise Exception(
            f"Failed to fetch the page, status code: {response.status_code}"
        )


def get_normalize_keywords(keywords):
    normalized_keywords = {}
    for keyword in keywords:
        normalized_keyword = keyword.replace("-", "").lower()
        if keyword not in normalized_keywords:
            normalized_keywords[keyword] = normalized_keyword  # 保存最终标准化形式
    return normalized_keywords


def extract_arxiv_submissions_from_html(content, keywords):
    soup = BeautifulSoup(content, "html.parser")
    normalize_keywords = get_normalize_keywords(keywords)
    keyword_submissions = {normalize_keywords[keyword]: [] for keyword in keywords}

    submissions = []

    for div in soup.find_all("div", class_="meta"):  # 找到每一个 submission 的信息
        submission = {}

        # 提取 ID
        link_tag = div.parent.find_previous_sibling().find("a", title="Abstract")
        if link_tag:
            submission["id"] = link_tag.get("id")

        # 提取标题
        title_tag = div.find("div", class_="list-title mathjax")
        if title_tag:
            submission["title"] = title_tag.text.replace("Title:", "").strip()

        # 提取作者列表
        authors_tag = div.find("div", class_="list-authors")
        if authors_tag:
            authors = [a.text.strip() for a in authors_tag.find_all("a")]
            submission["authors"] = authors

        # 提取主题
        subjects_tag = div.find("div", class_="list-subjects")
        if subjects_tag:
            subjects_text = subjects_tag.text.replace("Subjects:", "").strip()
            subjects_parts = [subject.strip() for subject in subjects_text.split(";")]
            subjects = []
            for part in subjects_parts:
                match = re.match(r"(.+?) \((.+?)\)", part)
                if match:
                    subjects.append(match.group(2).strip())
                else:
                    subjects.append(part)
            submission["subjects"] = subjects

        # 使用 fnmatch 进行模糊搜索并存储到对应的关键词字典中
        matched_keywords = [
            keyword
            for keyword in keywords
            if fnmatch.fnmatch(submission["title"].lower(), f"*{keyword.lower()}*")
        ]
        if matched_keywords:
            submissions.append(submission)
            for keyword in matched_keywords:
                keyword_submissions[normalize_keywords[keyword]].append(submission)

    return keyword_submissions


def write_article(
    result_list, md_filename, field_name="领域内", wc_path="../wc/wordcloud.png"
):
    start_time, end_time = calculate_date_range()
    start_time = start_time.strftime("%m/%d")
    end_time = end_time.strftime("%m/%d")

    today = datetime.now().strftime("%Y年%m月%d日")

    wechat = Wechat(appid=private.APPID_WECHAT, secret=private.SECRET_WECHAT)
    wc_url = wechat.upload_image(wc_path)

    article = {
        "author": "Zev",
        "title": f"ARXIV日报 | [{today}] {EN_CN[field_name.lower()]}论文汇总",
        "thumb_media_id": "Chllbq2zOxVPbLlhZbiIIZdwE2I9G0mru67oHSgjOn5pzOipXIwrHJUGxyPeylrR",
    }

    # content = f"<h1 style='color:blue;'>ARXIV日报 | [{today}] {field_name} 相关论文每日汇总</h1><br>\n"
    # content = "\n"
    content = f"<img src='{wc_url}' height='400'><br>\n"
    content += f"<font style='font-size:13px; color:#BABABA;'> {today}，共有{len(result_list)}篇相关论文在Arxiv更新。</font><br>\n"

    # 添加目录
    content += "<h1 style='font-size:18px;'>目录</h1><br>\n"
    for idx, paper_obj in enumerate(result_list, start=1):
        content += f"<font style='font-size:13px; color:#0E0E0E;'>{idx}. {paper_obj.title}</font><br>\n"
    content += "\n<hr><br>\n"

    content += "<h1 style='font-size:18px;'>今日论文</h1>\n"
    for idx, paper_obj in enumerate(result_list, start=1):
        content += f"<font style='font-size:16px; color:#0E0E0E; background-color:#FEDF25'>{idx}. {paper_obj.title}</font><br>\n"
        if paper_obj.translated:
            content += f"<font style='font-size:14px; color:#0E0E0E;'>标题：{paper_obj.cn['title']}</font><br>\n"
        content += f"<font style='font-size:13px; color:#0E0E0E;'>作者: {paper_obj.authors}</font><br>\n"
        content += f"<font style='font-size:13px; color:#0E0E0E;'>链接: <font style='color:#1a0dab;'>{paper_obj.link}</font></font><br>\n"

        content += f"<font style='font-size:14px; color:#0E0E0E;'>Abstract: {paper_obj.abstract}</font><br>\n"
        if paper_obj.translated:
            content += f"<font style='font-size:14px; color:#0E0E0E;'>摘要：{paper_obj.cn['abstract']}</font><br><br>\n"
        else:
            content += "<br><br>\n"

    # with open(md_filename, 'w', encoding='utf-8') as file:
    #     file.write(content)

    logging.info("Markdown file written successfully!")

    article["content"] = content

    # delete the wordclout image to save spaces
    delete_file(wc_path)

    return article


def init_logging(log_file_name):
    """初始化日志配置。"""
    import logging
    import coloredlogs

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    if logger.hasHandlers():
        logger.handlers.clear()

    file_handler = logging.FileHandler(log_file_name, mode="w")
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter(
        "%(asctime)s-%(levelname)s-%(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    coloredlogs.install(
        level="INFO",
        fmt="%(asctime)s-%(levelname)s-%(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        logger=logger,
    )
