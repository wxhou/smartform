import time
from datetime import datetime


def timestamp(ms=1):
    return int(time.time() * ms)


def current_date(fmt="%Y%m%d"):
    return datetime.now().strftime(fmt)





if __name__ == '__main__':
    print(timestamp())
    print(current_date())