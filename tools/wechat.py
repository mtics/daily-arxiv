import json
from urllib import parse, request
import time
import os
import requests
import pytz
import schedule
from datetime import datetime
import logging
from typing import Optional, Dict, Any, List
from functools import wraps


class WechatError(Exception):
    """自定义微信API错误类"""

    pass


def handle_wechat_api_error(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except requests.exceptions.RequestException as e:
            logging.error(f"Network error in {func.__name__}: {str(e)}")
            raise WechatError(f"Network error: {str(e)}")
        except json.JSONDecodeError as e:
            logging.error(f"JSON decode error in {func.__name__}: {str(e)}")
            raise WechatError(f"Invalid JSON response: {str(e)}")
        except Exception as e:
            logging.error(f"Unexpected error in {func.__name__}: {str(e)}")
            raise WechatError(f"Unexpected error: {str(e)}")

    return wrapper


class Wechat:
    def __init__(self, appid: str, secret: str, token_file: str = "./saves/token.json"):
        """
        初始化Wechat类

        Args:
            appid (str): 微信公众平台的AppID
            secret (str): 微信公众平台的AppSecret
            token_file (str): 存储access token的文件路径
        """
        self.appid = appid
        self.secret = secret
        self.token_file = token_file
        self.token = None
        self.expire_time = None
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/105.0.0.0 Safari/537.36"
        }
        self.load_token_from_file()

    def load_token_from_file(self) -> None:
        """从文件加载access token"""
        try:
            if os.path.exists(self.token_file):
                with open(self.token_file, "r") as file:
                    data = json.load(file)
                    self.token = data.get("access_token")
                    self.expire_time = data.get("expire_time")
                    if self.expire_time and time.time() > self.expire_time:
                        logging.info(
                            "Stored access token expired, fetching a new one..."
                        )
                        self.update_access_token()
                    else:
                        logging.info("Loaded access token from file.")
            else:
                self.update_access_token()
        except Exception as e:
            logging.error(f"Failed to load token from file: {str(e)}")
            self.update_access_token()

    @handle_wechat_api_error
    def update_access_token(self) -> None:
        """更新access token"""
        params = {
            "grant_type": "client_credential",
            "appid": self.appid,
            "secret": self.secret,
        }
        encoded_params = parse.urlencode(params)
        url = f"https://api.weixin.qq.com/cgi-bin/token?{encoded_params}"

        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        response_data = response.json()

        if "errcode" in response_data and response_data["errcode"] != 0:
            raise WechatError(
                f"WeChat API error: {response_data.get('errmsg', 'Unknown error')}"
            )

        self.token = response_data.get("access_token")
        self.expire_time = response_data.get("expires_in") + time.time()

        if self.token:
            logging.info("Successfully updated access token")
            self.save_token_to_file()
        else:
            raise WechatError("Failed to retrieve access token")

    def save_token_to_file(self) -> None:
        """保存access token到文件"""
        try:
            with open(self.token_file, "w") as file:
                json.dump(
                    {"access_token": self.token, "expire_time": self.expire_time}, file
                )
        except Exception as e:
            logging.error(f"Failed to save token to file: {str(e)}")

    @property
    def access_token(self) -> str:
        """获取有效的access token"""
        if self.expire_time and time.time() > self.expire_time:
            self.update_access_token()
        if not self.token:
            raise WechatError("No valid access token available")
        return self.token

    @handle_wechat_api_error
    def upload_image(self, img_path: str) -> str:
        """
        上传图片到微信服务器

        Args:
            img_path (str): 图片文件路径

        Returns:
            str: 图片URL
        """
        url = f"https://api.weixin.qq.com/cgi-bin/media/uploadimg?access_token={self.access_token}"

        with open(img_path, "rb") as img_file:
            img = {os.path.basename(img_path): img_file}
            response = requests.post(url, files=img)
            response.raise_for_status()
            response_data = response.json()

        if "errcode" in response_data and response_data["errcode"] != 0:
            raise WechatError(
                f"WeChat API error: {response_data.get('errmsg', 'Unknown error')}"
            )

        return response_data["url"]

    @handle_wechat_api_error
    def upload_draft(self, articles: List[Dict[str, Any]]) -> str:
        """
        上传草稿到微信服务器

        Args:
            articles (List[Dict[str, Any]]): 文章列表

        Returns:
            str: 媒体ID
        """
        data = {"articles": articles}
        url = f"https://api.weixin.qq.com/cgi-bin/draft/add?"

        response = requests.post(
            url,
            params={"access_token": self.access_token},
            headers=self.headers,
            data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        )
        response.raise_for_status()
        response_data = response.json()

        if "errcode" in response_data and response_data["errcode"] != 0:
            raise WechatError(
                f"WeChat API error: {response_data.get('errmsg', 'Unknown error')}"
            )

        return response_data["media_id"]

    @handle_wechat_api_error
    def publish(self, media_id: str) -> Dict[str, Any]:
        """
        发布文章

        Args:
            media_id (str): 媒体ID

        Returns:
            Dict[str, Any]: 发布结果
        """
        logging.info(f"Publishing the article with media ID: {media_id}")

        url = "https://api.weixin.qq.com/cgi-bin/freepublish/submit?"
        data = {"media_id": media_id}

        response = requests.post(
            url,
            params={"access_token": self.access_token},
            headers=self.headers,
            data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        )
        response.raise_for_status()
        response_data = response.json()

        if "errcode" in response_data and response_data["errcode"] != 0:
            raise WechatError(
                f"WeChat API error: {response_data.get('errmsg', 'Unknown error')}"
            )

        logging.info(f"Successfully published article: {response_data}")
        return response_data


if __name__ == "__main__":
    import private

    wechat = Wechat(appid=private.APPID_WECHAT, secret=private.SECRET_WECHAT)
    print(wechat.access_token)
    wechat.upload_image(img_path="./saves/2024/11/2024-11-02/federated/wordcloud.png")
