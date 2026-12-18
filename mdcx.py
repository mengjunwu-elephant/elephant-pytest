import argparse
import time
from typing import Any
from pymycobot import UltraArmP1

from common1 import logger


# ===== 点位定义 =====
INIT_ANGLES = [0.0, 0.0, 92.0, 0.0]
TRANSIT_ANGLES = [60.0, 0.0, 110.0, 0.0]

PICK_UP = [224.97, 140.74, 76.24, 32.03]
PICK_DOWN = [224.97, 140.74, 16.24, 32.03]

STACK = [
    [-43.99, 271.04, -77.35, 75],
    [1.01, 271.04, -77.35, 75],
    [46.01, 271.04, -77.35, 75],
    [-43.99, 226.04, -77.35, 75],
    [1.01, 226.04, -77.35, 75],
    [46.01, 226.04, -77.35, 75],
    [-43.99, 271.04, -47.35, 75],
    [1.01, 271.04, -47.35, 75],
    [46.01, 271.04, -47.35, 75],
]
STACK_UP = [
    [-43.99, 271.04, -17.35, 75],
    [1.01, 271.04, -17.35, 75],
    [46.01, 271.04, -17.35, 75],
    [-43.99, 226.04, -17.35, 75],
    [1.01, 226.04, -17.35, 75],
    [46.01, 226.04, -17.35, 75],
    [-43.99, 271.04, -47.35, 75],
    [1.01, 271.04, -47.35, 75],
    [46.01, 271.04, -47.35, 75],
]


def wait_motion_done(mc: UltraArmP1, timeout_sec: float = 30.0) -> bool:
    start = time.time()
    time.sleep(0.2)
    while True:
        if time.time() - start > timeout_sec:
            logger.warning("等待运动停止超时")
            return False
        try:
            moving = mc.get_run_status()
        except Exception as e:
            logger.warning("get_run_status 异常：%s", e)
            time.sleep(0.05)
            continue
        if not moving:
            time.sleep(0.2)
            return True
        time.sleep(0.05)


def move_angle(mc: UltraArmP1, angles: list[float], speed: int) -> bool:
    try:
        mc.set_angles(angles, speed)
        return wait_motion_done(mc)
    except Exception as e:
        logger.warning("角度运动异常：%s", e)
        return False


def move_coord(mc: UltraArmP1, coords: list[float], speed: int) -> bool:
    try:
        mc.set_coords(coords, speed, 1)
        return wait_motion_done(mc)
    except Exception as e:
        logger.warning("坐标运动异常：%s", e)
        return False


def safe_move(mc: UltraArmP1, coords: list[float], speed: int) -> bool:
    try:
        mc.set_coord(3, 100, speed)
        if not wait_motion_done(mc):
            return False
        up_coords = [coords[0], coords[1], 100, coords[3]]
        mc.set_coords(up_coords, speed, 1)
        if not wait_motion_done(mc):
            return False
        mc.set_coords(coords, speed, 1)
        return wait_motion_done(mc)
    except Exception as e:
        logger.warning("安全移动异常：%s", e)
        return False


def run_pick_and_place(mc: UltraArmP1, speed: int) -> None:
    logger.info("回初始点：%s", INIT_ANGLES)
    if not move_angle(mc, INIT_ANGLES, speed):
        logger.error("回初始点失败，退出")
        return

    for i in range(9):
        logger.info("===== 开始码第 %d 个 =====", i + 1)

        # 取料
        if not move_coord(mc, PICK_UP, speed):
            logger.error("取料点上方移动失败，退出")
            break
        if not move_coord(mc, PICK_DOWN, speed):
            logger.error("取料点下降失败，退出")
            break
        if not move_coord(mc, PICK_UP, speed):
            logger.error("取料抬升失败，退出")
            break

        # 过渡
        if not move_angle(mc, TRANSIT_ANGLES, speed):
            logger.error("过渡点移动失败，退出")
            break

        # 码垛
        if not move_coord(mc, STACK_UP[i], speed):
            logger.error("码垛点上方移动失败，退出")
            break
        if not move_coord(mc, STACK[i], speed):
            logger.error("码垛点下降失败，退出")
            break
        if not move_coord(mc, STACK_UP[i], speed):
            logger.error("码垛抬升失败，退出")
            break

        # 回过渡点 + 回初始点
        if not move_angle(mc, TRANSIT_ANGLES, speed):
            logger.error("回过渡点失败，退出")
            break
        if not move_angle(mc, INIT_ANGLES, speed):
            logger.error("回初始点失败，退出")
            break

        logger.info("===== 第 %d 个完成 =====", i + 1)

    logger.info("全部 9 个码垛完成")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="UltraArm P1 纯运动码垛脚本")
    parser.add_argument("--port", default="COM6", help="串口号")
    parser.add_argument("--baud", type=int, default=1_000_000, help="波特率")
    parser.add_argument("--speed", type=int, default=50, help="运动速度")
    parser.add_argument("--cycles", type=int, default=0, help="循环次数，0表示无限循环")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    mc = UltraArmP1(args.port, args.baud, debug=1)

    logger.info("码垛脚本启动：串口=%s，波特率=%s，速度=%s，循环=%s",
                args.port, args.baud, args.speed, args.cycles if args.cycles != 0 else "无限")

    try:
        count = 0
        while True:
            count += 1
            logger.info("========== 第 %d 轮 ==========", count)
            run_pick_and_place(mc, args.speed)

            if args.cycles > 0 and count >= args.cycles:
                logger.info("达到设定循环次数 %d，停止", args.cycles)
                break

            time.sleep(0.5)

    except KeyboardInterrupt:
        logger.info("收到中断信号")
    except Exception as e:
        logger.error("运行异常：%s", e)
        import traceback
        traceback.print_exc()
    finally:
        logger.info("回初始点")
        mc.set_angles(INIT_ANGLES, args.speed)
        time.sleep(2)
        mc.close()
        logger.info("程序结束")


if __name__ == "__main__":
    main()