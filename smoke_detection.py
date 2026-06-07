from utils.main_utils import check_url, check_path
from classes.yolo import YoloPredictor
from classes.main_config import MainConfig
import classes.sql_connect as sql

from PIL import Image
import numpy as np
import supervision as sv
import cv2
import os
import datetime
from pathlib import Path

class SmoDetection:
    def __init__(self, config, parent=None):

        # 变量设置
        self.smoke_threshold = 0 # 烟火阈值
        self.txt_id = 0 # 标签 id
        self.image_id = 0  # 图片 id

        self.yolo_init()  # 实例化YOLO
        self.load_config(config) # 配置加载

    # 实例化YOLO
    def yolo_init(self):
        self.yolo_predict = YoloPredictor()

    # 模型加载
    def model_load(self):
        # 创建模型文件夹
        check_path(self.config.models_path)
        self.pt_list = os.listdir(f'./{self.config.models_path}')
        self.pt_list = [file for file in self.pt_list if file.endswith('.pt') or file.endswith('.engine')]
        self.pt_list.sort(key=lambda x: os.path.getsize(f'./{self.config.models_path}/' + x))   #按文件大小排序

    # JSON配置文件初始化
    def load_config(self, config):
        self.config = config

        self.select_model = self.config.select_model

        self.yolo_predict.save_txt = self.config.save_txt # 保存标签
        self.yolo_predict.save_res = self.config.save_res # 保存结果
        self.yolo_predict.save_txt_path = self.config.save_txt_path
        self.yolo_predict.save_res_path = self.config.save_res_path
        self.yolo_predict.new_model_name = f"./{self.config.models_path}/%s" % self.select_model
        self.yolo_predict.arg_ratio = self.config.arg_ratio

        self.yolo_predict.show_labels = self.config.show_labels  # 标签

        self.open_fold = self.config.open_fold
        img_path = Path(self.open_fold)
        jpg_files = [str(file) for file in img_path.rglob('*.jpg')]
        self.yolo_predict.source = jpg_files[0]

        print(self.yolo_predict.source)
        print(self.select_model)

        # 预测图片

    def img_predict(self, timestamp: datetime):

        if check_url(self.yolo_predict.source):
            print("目标路径含有中文！")
            return 0.0

        # 读取照片
        image = cv2.imread(self.yolo_predict.source)

        # 加载模型
        model = self.yolo_predict.load_yolo_model()
        # 获取数据源
        iter_model = iter(model.track(source=image, show=False))
        result = next(iter_model)  # 这里是检测的核心，
        # 如果没有目标
        if result.boxes.id is None:
            print("该图片中没有要检测的目标哟！")
            self.yolo_predict.source = ''
            return 0.0

        # 如果有目标
        detections = sv.Detections.from_ultralytics(result)
        detections.tracker_id = result.boxes.id.cpu().numpy().astype(int)
        # 画标签
        coverage_ratio, img_box = self.yolo_predict.creat_labels(detections, image, model)

        print(f'coverage_ratio=%.02f' % coverage_ratio)

        # 保存检测图片
        if self.yolo_predict.save_res:
            check_path(self.config.save_res_path)  # 检查保存路径
            # 存在同名文件，自增 self.image_id 直至文件不存在
            while os.path.exists(f'{self.config.save_res_path}/detected_{timestamp.strftime("%Y%m%d%H%M%S")}_{self.image_id}.jpg'):
                self.image_id += 1
            # 将 BGR 格式的 frame 转换为 RGB 格式
            rgb_frame = cv2.cvtColor(img_box, cv2.COLOR_BGR2RGB)
            # 把 rgb_frame 转换为 numpy格式 就行了
            numpy_frame = np.array(rgb_frame)
            Image.fromarray(numpy_frame).save(f'{self.config.save_res_path}/detected_{timestamp.strftime("%Y%m%d%H%M%S")}_{self.image_id}.jpg')

        # 存储检测信息到数据库
        '''
        if self.yolo_predict.save_txt:
            check_path(self.config.save_txt_path)  # 检查保存路径
            # 存在同名文件，自增 self.txt_id 直至文件不存在
            while os.path.exists(f"{self.config.save_txt_path}/result_{self.txt_id}.jpg"):
                self.txt_id += 1

            with open(f'{self.config.save_txt_path}/result_{self.txt_id}.txt', 'a') as f:
                f.write(
                    # '当前时刻屏幕信息:' +str(labels_write) +
                    f'检测时间: {datetime.datetime.now().strftime("%Y-%m-%d-%H:%M:%S")}' +
                    f' 烟雾火焰目标总数: {len(detections.tracker_id)}')
                f.write('\n')
        '''
        detect_class = self.yolo_predict.get_each_number(detections, model)
        sql.save_detection(timestamp, detect_class['fire'], detect_class['smoke'], coverage_ratio)
        return coverage_ratio

if __name__ == "__main__":
    timestamp = datetime.datetime(2025, 6, 30, 12, 0, 0)
    config = MainConfig("G:/dev/smoke-detection/config/config.json")
    smd = SmoDetection(config)
    smd.img_predict(timestamp)

