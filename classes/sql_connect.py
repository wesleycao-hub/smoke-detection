# -*- coding: utf-8 -*-
# @Author : pan
# @Description : 本模块为数据库操作模块，包括连接参数及增删查改功能（还未对接）
# @Date : 2023年7月27日10:28:50
import string
from pprint import pprint
import pymysql
import pandas as pd
from datetime import date, datetime, timedelta
from classes.main_config import MainConfig

# DB_CONFIG = {
# 	"host": "127.0.0.1",
# 	"port": 3306,
# 	"user": "root",
# 	"passwd": "123456",
# 	"db": "test",
# 	"charset": "utf8"
# }

class SQLManager(object):

	# 初始化实例方法
	def __init__(self):
		self.conn = None
		self.cursor = None
		self.config = MainConfig("D:/dev/smoke-detection/config/config.json")
		# 数据库配置
		self.host = self.config.host
		self.port = self.config.port
		self.user = self.config.user
		self.passwd = self.config.passwd
		self.db = self.config.db
		self.charset = self.config.charset
		self.tablename = self.config.tablename
		# 连接数据库
		self.connect()

	# 连接数据库
	def connect(self):
		self.conn = pymysql.connect(
			host=self.host,
			port=self.port,
			user=self.user,
			passwd=self.passwd,
			db=self.db,
			charset=self.charset
		)
		self.cursor = self.conn.cursor(cursor=pymysql.cursors.DictCursor)

	# 查询多条数据
	def get_list(self, sql, args=None)->list:
		self.cursor.execute(sql, args)
		result = self.cursor.fetchall()
		return result

	# 查询单条数据
	def get_one(self, sql, args=None) ->dict:
		self.cursor.execute(sql, args)
		result = self.cursor.fetchone()
		return result

	# 执行单条SQL语句
	def modify(self, sql, args=None):
		self.cursor.execute(sql, args)
		self.conn.commit()

	# 我如果要批量执行多个创建操作，虽然只建立了一次数据库连接但是还是会多次提交，可不可以改成一次连接，一次提交呢？
	# 可以，只需要用上pymysql的executemany()方法就可以了。

	# 执行多条SQL语句
	def multi_modify(self, sql, args=None):
		self.cursor.executemany(sql, args)
		self.conn.commit()

	# 创建单条记录的语句
	def create(self, sql, args=None):
		self.cursor.execute(sql, args)
		self.conn.commit()
		last_id = self.cursor.lastrowid
		return last_id

	# 关闭数据库cursor和连接
	def close(self):
		self.cursor.close()
		self.conn.close()

	# 进入with语句自动执行
	def __enter__(self):
		return self

	# 退出with语句块自动执行
	def __exit__(self, exc_type, exc_val, exc_tb):
		self.close()

def get_weather_data(start_time, end_time):
	with SQLManager() as sql_manager:
		"""从数据库获取气象数据"""
		query = f"""
		SELECT * 
		FROM {sql_manager.tablename} 
		WHERE time BETWEEN '{start_time}' AND '{end_time}'
		ORDER BY time
		"""
		result = sql_manager.get_list(query)
		df = pd.DataFrame(result)
	return df

def get_daily_risk(start_time, end_time):
	with SQLManager() as sql_manager:
		"""从数据库获取气象数据"""
		query = f"SELECT avg(total_risk) avg_risk, max(total_risk) max_risk, min(total_risk) min_risk " \
				f"FROM hourly_risks WHERE time BETWEEN '{start_time}' AND '{end_time}' group by time"
		result = sql_manager.get_list(query)
		df = pd.DataFrame(result)
	return df

def get_prev_fwi(date):
	with SQLManager() as sql_manager:
		"""获取前一天的FWI中间值"""
		query = f"SELECT ffmc, dmc, dc FROM fwi_daily WHERE date = '{date}'"

		result = sql_manager.get_one(query)

		if result is not None:
			return {
				'ffmc': result['ffmc'],
				'dmc': result['dmc'],
				'dc': result['dc']
			}

	# 默认初始值
	return {'ffmc': 85.0, 'dmc': 6.0, 'dc': 15.0}


def get_current_fwi(date):
	with SQLManager() as sql_manager:
		"""获取当日FWI值"""
		query = f"SELECT fwi FROM fwi_daily WHERE date = '{date}'"
		result = sql_manager.get_one(query)
	return {'fwi': result['fwi']} if result is not None else None

def save_daily_fwi(date, ffmc, dmc, dc, isi, bui, fwi):
	with SQLManager() as sql_manager:
		sql = f"DELETE FROM fwi_daily WHERE date = '{date}'"
		sql_manager.modify(sql)
		sql = f"INSERT INTO fwi_daily (date, ffmc, dmc, dc, isi, bui, fwi) VALUES ('{date}',{ffmc},{dmc},{dc},{isi},{bui},{fwi})"
		sql_manager.modify(sql)

def save_detection(timestamp, fire, smoke, fire_cover):
	with SQLManager() as sql_manager:
		sql = f"DELETE FROM hourly_detect WHERE time = '{timestamp}'"
		sql_manager.modify(sql)
		sql = f"INSERT INTO hourly_detect (time, fire, smoke, fire_cover) VALUES ('{timestamp}',{fire},{smoke},{fire_cover})"
		sql_manager.modify(sql)

def save_risk(timestamp, total_risk, fwi_factor, wind_effect, fire_cover):
	with SQLManager() as sql_manager:
		sql = f"DELETE FROM hourly_risks WHERE time = '{timestamp}'"
		sql_manager.modify(sql)
		sql = f"INSERT INTO hourly_risks (time, total_risk, fwi_factor, wind_effect, fire_cover) " \
			  f"VALUES ('{timestamp}',{total_risk},{fwi_factor},{wind_effect},{fire_cover})"
		sql_manager.modify(sql)

def save_daily_report(report):
	with SQLManager() as sql_manager:
		sql = f"DELETE FROM risk_reports WHERE date = '{report['date']}'"
		sql_manager.modify(sql)
		sql = f"INSERT INTO risk_reports (date, fire_cover,wind_effect, max_risk, min_risk, avg_risk, fwi) " \
			  f"VALUES ('{report['date']}',{report['fire_cover']},{report['wind_effect']},{report['max_risk']}," \
			  f"{report['min_risk']},{report['avg_risk']},{report['fwi']})"
		sql_manager.modify(sql)

if __name__ == "__main__":
	# 方法1：
	#如果你的应用程序需要频繁地进行数据库操作且要求高效率，可以选择使用全局对象的方式
	#db = SQLManager()
	#show_data_db1 = db.get_list('select * from ws_data_311b29d7611809f4 ')
	#pprint(show_data_db1)

	# 方法2：
	# 如果你的应用程序只偶尔需要进行数据库操作或者需要更加严谨的资源管理，可以选择使用 with 语句的方式。
	start_date = datetime(2025, 6, 21, 12)
	end_date = start_date + timedelta(minutes=1)

	result = get_weather_data(start_date, end_date)

	for index, row in result.iterrows():
		print(f"time={row['time']} temp={row['temp']} humi={row['humi']} rain={row['rain_total']}")

	cur_date = date(2025,6,21)

	pre_fwi = get_prev_fwi(cur_date)
	print(f"ffmc={pre_fwi['ffmc']} dmc={pre_fwi['dmc']} dc={pre_fwi['dc']}")

	cur_fwi = get_current_fwi(cur_date)
	print(f"fwi={cur_fwi['fwi']}")
