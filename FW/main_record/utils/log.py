from __future__ import annotations
import logging
from typing import Optional

# logging 통해 파이썬 라이브러리에 정의된 상수값 사용하는것
def get_logger(name: str = "cctv", *, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(level) # 로거 레벨 최신화

    # 이미 핸들러가 붙어있다면 핸들러 레벨도 최신화 후 반환
    if logger.handlers:
        # 핸들러 여러개 가질 수도 있어서 모든 핸들러 레벨 새로 맞추기 위해
        # 근데 StreamHandler 하나만 붙을거라서 필요 없을것 같긴함.
        for h in logger.handlers:
            h.setLevel(level)
        return logger
    
    h = logging.StreamHandler()
    h.setLevel(level)

    # 터미널에 출력하는 핸들러를 하나 만든다.
    fmt = logging.Formatter("[%(asctime)s] %(levelname)s %(name)s: %(message)s", datefmt="%Y-%m-%dT%H:%M:%S%z")
    h.setFormatter(fmt) # 핸들러에 적용
    logger.addHandler(h) # 로거에 장착
    logger.propagate = False # 상위 로거 전파 방지 
    return logger
