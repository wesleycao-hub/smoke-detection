import math
from datetime import date, datetime, timedelta
import classes.sql_connect as sql
from smoke_detection import SmoDetection
from classes.main_config import MainConfig

class FWICalculator:
    """
    加拿大森林火险天气指数(FWI)系统计算器
    输入参数：
    - prev_ffmc: 前一天的FFMC值（默认85.0）
    - prev_dmc: 前一天的DMC值（默认6.0）
    - prev_dc: 前一天的DC值（默认15.0）
    - temp: 当前气温（摄氏度）
    - rh: 当前相对湿度（%）
    - wind: 当前风速（km/h）
    - prec: 过去24小时降水量（mm）
    - month: 当前月份（1-12），用于日长因子调整
    - lat: 纬度（度），用于日长因子调整（北纬为正，南纬为负）
    """

    def __init__(self):
        self.config = MainConfig("D:/dev/smoke-detection/config/config.json")
        self.latitude = self.config.lat
        self.slope_direction = self.config.slope
        self.elevation = self.config.elevation

        # 模型参数
        self.weights = {
            'fire_coverage': 0.30,
            'fwi': 0.60,
            'wind_effect': 0.10
        }

    def calc_ffmc(self, prev_ffmc, temp, rh, wind, prec):
        """计算细小可燃物湿度码(FFMC)"""
        # 初始湿度调整
        mo = 147.2 * (101 - prev_ffmc) / (59.5 + prev_ffmc)

        # 降水效应
        if prec > 0.5:
            rf = prec - 0.5
            if mo <= 150:
                mr = mo + 42.5 * rf * math.exp(-100 / (251 - mo)) * (1 - math.exp(-6.93 / rf))
            else:
                mr = mo + 42.5 * rf * math.exp(-100 / (251 - mo)) * (1 - math.exp(-6.93 / rf)) + 0.0015 * (
                        mo - 150) ** 2 * math.sqrt(rf)
            mr = min(mr, 250)
            mo = mr

        # 干燥/湿润过程计算
        ed = 0.942 * (rh ** 0.679) + 11 * math.exp((rh - 100) / 10) + 0.18 * (21.1 - temp) * (1 - math.exp(-0.115 * rh))
        ew = 0.618 * (rh ** 0.753) + 10 * math.exp((rh - 100) / 10) + 0.18 * (21.1 - temp) * (1 - math.exp(-0.115 * rh))

        if mo > ed:
            ko = 0.424 * (1 - (rh / 100) ** 1.7) + 0.0694 * math.sqrt(wind) * (1 - (rh / 100) ** 8)
            kd = ko * 0.581 * math.exp(0.0365 * temp)
            m = ed + (mo - ed) * math.exp(-kd)
        elif mo < ew:
            kl = 0.424 * (1 - ((100 - rh) / 100) ** 1.7) + 0.0694 * math.sqrt(wind) * (1 - ((100 - rh) / 100) ** 8)
            kw = kl * 0.581 * math.exp(0.0365 * temp)
            m = ew - (ew - mo) * math.exp(-kw)
        else:
            m = mo

        # 转换为FFMC值
        ffmc = (59.5 * (250 - m)) / (147.2 + m)
        return max(0, min(ffmc, 101))

    def calc_dmc(self, prev_dmc, temp, rh, prec, month):
        """计算腐殖质湿度码(DMC)"""
        # 获取日长因子
        day_length_factor = self.get_day_length_factor(month, self.latitude)

        # 温度效应
        temp_effect = 1.894 * (temp + 1.1) * (100 - rh) * day_length_factor * 1e-4

        # 降水效应
        mo = prev_dmc
        if prec > 1.5:
            re = 0.92 * prec - 1.27
            mo = 20 + math.exp(5.6348 - prev_dmc / 43.43)

            if mo <= 33:
                b = 100 / (0.5 + 0.3 * mo)
            elif mo <= 65:
                b = 14 - 1.3 * math.log(mo)
            else:
                b = 6.2 * math.log(mo) - 17.2

            rw = re * b
            wmi = 1e4 * (prec - rw) / (48.77 + b * (prec - rw))
            if wmi < 0:
                wmi = prev_dmc
            pr = wmi
        else:
            pr = mo

        # 计算新的DMC
        dmc = pr + 100 * temp_effect
        return max(0, dmc)

    def calc_dc(self, prev_dc, temp, prec, month):
        """计算干旱码(DC)"""
        # 获取日长因子
        day_length_factor = self.get_day_length_factor(month, self.latitude)

        # 温度效应
        temp_effect = 0.36 * (temp + 2.8) + day_length_factor

        # 降水效应
        dc = prev_dc
        if prec > 2.8:
            rd = 0.83 * prec - 1.27
            qo = 800 * math.exp(-dc / 400)
            qr = qo + 3.937 * rd
            dr = 400 * math.log(800 / qr) if qr > 0 else 0
            dr = min(dr, dc)
            dc = dr

        # 计算新的DC
        dc = dc + temp_effect
        return max(0, dc)

    def get_day_length_factor(self, month, lat):
        """获取日长因子（用于DMC和DC计算）"""
        # 北纬调整
        if lat >= 0:
            if month in [4, 9]: return 0.9
            if month in [5, 8]: return 1.2
            if month in [6, 7]: return 1.4
            if month in [3, 10]: return 0.6
            return 0.5  # 其他月份

        # 南纬调整（季节相反）
        if month in [3, 10]: return 1.4
        if month in [4, 9]: return 1.2
        if month in [5, 8]: return 0.9
        if month in [2, 11]: return 0.6
        return 0.5  # 其他月份

    def calc_isi(self, ffmc, wind):
        """计算初始蔓延指数(ISI)"""
        mo = 147.2 * (101 - ffmc) / (59.5 + ffmc)
        ff = 19.115 * math.exp(mo * -0.1386) * (1 + (mo ** 5.31) / 4.93e7)
        fw = math.exp(0.05039 * wind)
        return ff * fw

    def calc_bui(self, dmc, dc):
        """计算累积指数(BUI)"""
        if dmc <= 0.4 * dc:
            return 0.8 * dmc * dc / (dmc + 0.4 * dc)
        else:
            return dmc - (1 - 0.8 * dc / (dmc + 0.4 * dc)) * (0.92 + (0.0114 * dmc) ** 1.7)

    def calc_fwi(self, isi, bui):
        """计算火险天气指数(FWI)"""
        if bui <= 80:
            bb = 0.1 * isi * (0.626 * bui ** 0.809 + 2)
        else:
            bb = 0.1 * isi * (1000 / (25 + 108.64 * math.exp(-0.023 * bui)))

        # 计算FWI
        if bb <= 1.0:
            fwi = bb
        else:
            fwi = math.exp(2.72 * (0.434 * math.log(bb))) ** 0.647

        return fwi

    def calculate_wind_effect(self, timestamp: datetime):
        """
        风效应计算
        公式: WE = (WS/30) * [1 + cos(WD - Slope_Direction)]
        """
        end_date = timestamp + timedelta(minutes=10)
        current_data = sql.get_weather_data(timestamp, end_date)
        if current_data.empty:
            return 0.0

        wind_speed = current_data['wind_speed'].iloc[0] / 10 * 3.6
        wind_direction = current_data['wind_dir'].iloc[0]

        # 计算风向与坡度方向的夹角差
        angle_diff = abs(wind_direction - self.slope_direction) % 360
        angle_diff = min(angle_diff, 360 - angle_diff)
        direction_factor = 1 + math.cos(math.radians(angle_diff))

        # 风速因子
        speed_factor = min(1.0, wind_speed / 30.0)

        # 综合风效应
        wind_effect = speed_factor * direction_factor

        # 考虑海拔修正
        elevation_factor = 1 + min(0.3, self.elevation / 2000)

        return min(1.0, wind_effect * elevation_factor)

    def calculate_daily_fwi(self, date: date):
        """
        计算每日FWI指数（加拿大森林火险天气指数）
        需要中午12点的气象数据和24小时降雨量
        """
        # 获取当天中午12点数据
        noon_time = datetime.combine(date, datetime.min.time()) + timedelta(hours=12)
        end_date = noon_time + timedelta(minutes=10)
        daily_data = sql.get_weather_data(noon_time, end_date)

        if daily_data.empty:
            return None

        # 获取前一天的FWI中间值
        prev_date = date - timedelta(days=1)
        prev_fwi = sql.get_prev_fwi(prev_date)

        # 获取24小时降雨量
        start_24h = noon_time - timedelta(days=1)
        rain_data = sql.get_weather_data(start_24h, end_date)
        rain_24h = (rain_data['rain_total'].iloc[-1] - rain_data['rain_total'].iloc[0]) / 10

        # 提取气象参数
        temp = daily_data['temp'].iloc[0] / 10
        rh = daily_data['humi'].iloc[0] / 10
        wind = daily_data['wind_speed'].iloc[0] / 10 * 3.6
        month = date.month

        # 计算FWI组件
        ffmc = self.calc_ffmc(prev_fwi['ffmc'], temp, rh, wind, rain_24h)
        dmc = self.calc_dmc(prev_fwi['dmc'], temp, rh, rain_24h, month)
        dc = self.calc_dc(prev_fwi['dc'], temp, rain_24h, month)
        isi = self.calc_isi(ffmc, wind)
        bui = self.calc_bui(dmc, dc)
        fwi = self.calc_fwi(isi, bui)

        # 保存当日FWI
        sql.save_daily_fwi(date, ffmc, dmc, dc, isi, bui, fwi)

        return {
            'ffmc': ffmc,
            'dmc': dmc,
            'dc': dc,
            'isi': isi,
            'bui': bui,
            'fwi': fwi
        }

    def calculate_risk(self, timestamp):
        """
        计算指定时间点的综合山火风险指数
        """

        # 获取当日FWI
        date = timestamp.date()
        fwi_data = sql.get_current_fwi(date)
        if fwi_data is None:
            prev_date = date - timedelta(days=1)
            fwi_data = sql.get_current_fwi(prev_date)

        # 1. 火险天气指数因子
        fwi_factor = min(1.0, fwi_data['fwi'] / 50.0) if fwi_data else 0.0

        # 2. 风效应
        wind_effect = self.calculate_wind_effect(timestamp)

        # 3. 火点覆盖比例
        smd = SmoDetection(self.config)
        fire_coverage = smd.img_predict(timestamp)

        # 多因子融合
        total_risk = (
                self.weights['fire_coverage'] * fire_coverage +
                self.weights['fwi'] * fwi_factor +
                self.weights['wind_effect'] * wind_effect
        )

        sql.save_risk(timestamp, total_risk, fwi_factor, wind_effect, fire_coverage)

        return {
            'timestamp': timestamp,
            'total_risk': min(1.0, max(0, total_risk)),
            'fwi_factor': fwi_factor,
            'wind_effect': wind_effect,
            'fire_coverage': fire_coverage,
            'fwi': fwi_data['fwi'] if fwi_data else 0.0
        }

    def generate_daily_report(self, timestamp):
        """生成每日山火风险报告"""
        # 计算当日FWI
        date = timestamp.date()
        fwi_data = self.calculate_daily_fwi(date)

        risk_data = self.calculate_risk(timestamp)

        start_time = datetime.combine(date, datetime.min.time())
        end_time = datetime.combine(date, datetime.max.time())

        # 获取风险日统计值
        hourly_risks = sql.get_daily_risk(start_time, end_time)

        # 生成报告
        report = {
            'date': date,
            'fwi': fwi_data['fwi'] if fwi_data else 0.0,
            'fire_cover': risk_data['fire_coverage'],
            'max_risk': hourly_risks['max_risk'].iloc[0],
            'min_risk': hourly_risks['min_risk'].iloc[0],
            'avg_risk': hourly_risks['min_risk'].iloc[0],
            'wind_effect': risk_data['wind_effect'],
        }

        # 保存报告到数据库
        sql.save_daily_report(report)

        return report


# 示例用法
if __name__ == "__main__":
    # 创建计算器实例（可以设置前一天的值）
    fwi_calc = FWICalculator()
    '''
    start_date = date(2025, 6, 30)

    # 计算所有指数
    results = fwi_calc.calculate_daily_fwi(start_date)

    # 打印结果
    print("加拿大森林火险天气指数(FWI)系统计算结果:")
    print(f"FFMC (细小可燃物湿度码): {results['ffmc']} - 表示细小枯枝落叶的干燥程度")
    print(f"DMC (腐殖质湿度码): {results['dmc']} - 表示中等深度有机层的干燥程度")
    print(f"DC (干旱码): {results['dc']} - 表示深层干旱状况")
    print(f"ISI (初始蔓延指数): {results['isi']} - 表示火苗点燃后的初始蔓延速度")
    print(f"BUI (累积指数): {results['bui']} - 表示可用燃料量")
    print(f"FWI (火险天气指数): {results['fwi']} - 综合火险指标")

    # 火险等级评估
    fwi_max = 50
    fwi_value = results['fwi']
    fwi_value = min(1.0, fwi_value / fwi_max)
    if fwi_value < 5:
        danger_level = "低"
    elif fwi_value < 12:
        danger_level = "中"
    elif fwi_value < 24:
        danger_level = "高"
    elif fwi_value < 38:
        danger_level = "很高"
    else:
        danger_level = "极高"

    print(f"\nFWI: {fwi_value} 火险等级: {danger_level}")
    '''
    timestamp = datetime(2025, 7, 18, 11, 30, 0)
    risk = fwi_calc.generate_daily_report(timestamp)
    print(f"\nmin_risk: {risk['min_risk']} max_risk: {risk['max_risk']} avg_risk: {risk['avg_risk']}")
