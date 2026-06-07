import schedule
import time
from FWI import FWICalculator
from datetime import datetime


def job():
    fwi_calc = FWICalculator()
    curtime = datetime.now()
    risk = fwi_calc.generate_daily_report(curtime)
    print(f"\nmin_risk: {risk['min_risk']} max_risk: {risk['max_risk']} avg_risk: {risk['avg_risk']}")
    now = curtime.strftime("%Y-%m-%d %H:%M:%S")
    print(f"任务执行时间: {now}")


def run_all():
    """整30分钟执行一次任务"""
    while True:
        now = datetime.now()
        cur_min = now.minute
        if 0 == cur_min % 30:
            schedule.run_pending()
        time.sleep(5)


# 启动任务
if __name__ == "__main__":
    print("任务开始运行...")
    # 安排任务
    schedule.every(2).minutes.do(job)
    run_all()
