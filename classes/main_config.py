# -*- coding: utf-8 -*-
# @Author : pan
# @Description : 集成配置（单例模式）
# @Date : 2023年7月26日12:49:37

import json
import os


class MainConfig:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config_path="config.json"):
        if hasattr(self, 'initialized'):
            return
        self.initialized = True
        self.config_path = config_path

        # 默认配置
        self.iou = 0.5
        self.conf = 0.5
        self.rate = 1.0
        self.lat = 45.0
        self.slope = 135.0
        self.elevation = 300

        self.save_res = True
        self.save_txt = False
        self.save_res_path = "pre_result"
        self.save_txt_path = "pre_labels"
        self.models_path = "models"
        self.show_labels = True
        self.open_fold = os.getcwd()  # 设置为当前工作目录的路径
        self.select_model = "smoke_fire.pt"
        self.arg_ratio = 2.5

        self.host = "127.0.0.1"
        self.port = 3306
        self.user = "root"
        self.passwd = "1111"
        self.db = "test"
        self.charset = "utf8"
        self.tablename = "test_table"


        # 读取配置文件
        self.load_config()

    def load_config(self):
        # 如果文件不存在（写入，然后使用默认值）
        if not os.path.exists(self.config_path):
            self.save_config()
            return
        # 如果文件存在（修改默认值）
        with open(self.config_path) as f:
            try:
                config_data = json.load(f)
                # 读取配置
                self.iou = config_data.get("iou", self.iou)
                self.conf = config_data.get("conf", self.conf)
                self.rate = config_data.get("rate", self.rate)

                self.lat = config_data.get("lat", self.lat)
                self.slope = config_data.get("slope", self.slope)
                self.elevation = config_data.get("elevation", self.elevation)

                self.save_res_path = config_data.get("save_res_path", self.save_res_path)
                self.models_path = config_data.get("models_path", self.models_path)
                self.show_labels = config_data.get("show_labels", self.show_labels)

                self.open_fold = config_data.get("open_fold", self.open_fold)
                self.select_model = config_data.get("select_model", self.select_model)
                self.arg_ratio = config_data.get("arg_ratio", self.arg_ratio)

                self.host = config_data.get("host", self.host)
                self.port = config_data.get("port", self.port)
                self.user = config_data.get("user", self.user)
                self.passwd = config_data.get("passwd", self.passwd)
                self.db = config_data.get("db", self.db)
                self.charset = config_data.get("charset", self.charset)
                self.tablename = config_data.get("tablename", self.tablename)

            except (json.JSONDecodeError, KeyError, TypeError):
                #self.save_config()
                print("Config File is Error or NOT Found!\n")

    # 保存配置
    def save_config(self):
        new_config = {"iou": self.iou,
                      "conf": self.conf,
                      "rate": self.rate,
                      "save_res": self.save_res,
                      "save_txt": self.save_txt,
                      "save_res_path": self.save_res_path,
                      "save_txt_path": self.save_txt_path,
                      "models_path": self.models_path,
                      "open_fold": self.open_fold,
                      "show_labels": self.show_labels,
                      "select_model": self.select_model
                      }
        new_json = json.dumps(new_config, ensure_ascii=False, indent=2)
        with open(self.config_path, 'w', encoding='utf-8') as f:
            f.write(new_json)
        return


if __name__ == "__main__":
    config = MainConfig()
