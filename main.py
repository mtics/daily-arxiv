import argparse
import os.path
import time
import logging
from datetime import date
import schedule
from typing import Optional
from dataclasses import dataclass

from tools import private, tool, constant
from tools.wechat import Wechat, WechatError


@dataclass
class Config:
    """配置类，用于存储和管理程序配置"""

    keywords: list
    translated: bool
    wordcloud: str
    markdown: str
    save_path: str
    media_id: Optional[str] = None

    @classmethod
    def from_args(cls, args: argparse.Namespace) -> "Config":
        """从命令行参数创建配置对象"""
        return cls(
            keywords=args.keywords,
            translated=args.translated,
            wordcloud=args.wordcloud,
            markdown=args.markdown,
            save_path=args.save_path,
        )


def setup_logging(log_file: str = "saves/arxiv_search.log") -> None:
    """设置日志配置"""
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.FileHandler(log_file), logging.StreamHandler()],
    )


def write(cfg: Config) -> None:
    """
    搜索论文并写入文件

    Args:
        cfg (Config): 配置对象
    """
    try:
        cfg.media_id = tool.search_and_write(
            cfg.keywords, cfg.translated, cfg.wordcloud, cfg.markdown, cfg.save_path
        )
        logging.info(f"Successfully wrote articles with media ID: {cfg.media_id}")
    except Exception as e:
        logging.error(f"Failed to write articles: {str(e)}")
        raise


def publish(media_id: Optional[str]) -> None:
    """
    发布文章到微信公众号

    Args:
        media_id (Optional[str]): 媒体ID
    """
    if not media_id:
        logging.error("No media ID provided for publishing")
        return

    try:
        logging.info(f"Publishing the article with media ID: {media_id}")
        wechat = Wechat(appid=private.APPID_WECHAT, secret=private.SECRET_WECHAT)
        result = wechat.publish(media_id)
        logging.info(f"Successfully published article: {result}")
    except WechatError as e:
        logging.error(f"WeChat API error while publishing: {str(e)}")
    except Exception as e:
        logging.error(f"Unexpected error while publishing: {str(e)}")


def parse_args() -> Config:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="从arxiv.org搜索论文并将结果写入markdown文件和词云。"
    )
    parser.add_argument(
        "-k",
        "--keywords",
        nargs="+",
        type=str,
        default=["federated"],
        help="用于过滤论文的关键词。",
    )
    parser.add_argument(
        "-t",
        "--translated",
        type=bool,
        default=False,
        help="是否翻译标题和摘要。",
    )
    parser.add_argument(
        "-m", "--max_results", type=int, default=1000, help="最大结果数量。"
    )
    parser.add_argument(
        "-w",
        "--wordcloud",
        type=str,
        default="wordcloud.png",
        help="词云文件名。",
    )
    parser.add_argument(
        "-d",
        "--markdown",
        type=str,
        default="result.md",
        help="markdown文件名。",
    )
    parser.add_argument(
        "-f", "--field", type=str, default="领域", help="论文领域名称。"
    )
    parser.add_argument(
        "-s",
        "--save_path",
        type=str,
        default="./saves",
        help="保存结果的路径。",
    )

    args = parser.parse_args()
    return Config.from_args(args)


def main() -> None:
    """主函数"""
    try:
        # 设置日志
        setup_logging()

        # 解析命令行参数
        cfg = parse_args()

        # 设置定时任务
        schedule.every().day.at("21:00").do(write, cfg=cfg)
        schedule.every().day.at("08:00").do(publish, media_id=cfg.media_id)

        # 运行定时任务
        while True:
            schedule.run_pending()
            time.sleep(60)

        # cfg.translated = True
        # cfg.keywords = [
        #     "federated",
        #     "recommendation",
        #     "multimodal",
        #     "multi-modal",
        #     "agent",
        # ]
        # write(cfg)
        # # publish(cfg.media_id)

        # cfg

    except KeyboardInterrupt:
        logging.info("Program terminated by user")
    except Exception as e:
        logging.error(f"Program terminated due to error: {str(e)}")
        raise


if __name__ == "__main__":
    main()
