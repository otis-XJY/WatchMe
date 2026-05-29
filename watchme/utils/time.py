"""时间处理工具"""

from datetime import datetime, date


def format_duration(seconds: int) -> str:
    """
    格式化时长

    Args:
        seconds: 秒数

    Returns:
        格式化的时长字符串
    """
    if seconds < 60:
        return f"{seconds}秒"
    elif seconds < 3600:
        minutes = seconds // 60
        secs = seconds % 60
        return f"{minutes}分{secs}秒"
    else:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}小时{minutes}分"


def get_today() -> date:
    """获取今天的日期"""
    return date.today()


def get_now() -> datetime:
    """获取当前时间"""
    return datetime.now()


def is_same_day(dt1: datetime, dt2: datetime) -> bool:
    """判断是否同一天"""
    return dt1.date() == dt2.date()


def time_diff_in_seconds(dt1: datetime, dt2: datetime) -> int:
    """计算时间差（秒）"""
    return int(abs((dt2 - dt1).total_seconds()))
