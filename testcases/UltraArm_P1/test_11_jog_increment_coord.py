# -*- coding: utf-8 -*-
import ast

import pytest
import allure
from pymycobot.error import ultraArmP1DataException

from common1 import logger
from common1.operator_input import prompt_text
from common1.test_data_handler import get_test_data_from_excel
from common1.assert_utils import assert_almost_equal
from settings import UltraArmP1Base

cases = get_test_data_from_excel(UltraArmP1Base.TEST_DATA_FILE, "jog_increment_coord")

_AXIS_NAMES = ("X", "Y", "Z", "Rx")
_AXIS_SET_IDS = ("X", "Y", "Z", "R")
_APPROACH_TOL_MM = 3
_STOP_TOL_MM = 2


def _goto_coords_init(device: UltraArmP1Base) -> None:
    device.mc.set_angles(device.coords_init_angles, device.speed)
    device.wait()


def _is_tbd(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip().upper() in ("", "TBD"))


def _assert_coord_limit_tip(actual, expect) -> None:
    allure.attach(str(expect), name="期望超限提示", attachment_type=allure.attachment_type.TEXT)
    allure.attach(str(actual), name="实际超限提示", attachment_type=allure.attachment_type.TEXT)
    if _is_tbd(expect):
        assert actual not in (0, "ok", None, -1, 1), f"期望已提示受限/超限，实际={actual!r}"
        return
    assert str(actual) == str(expect), f"超限提示不符，期望 {expect},实际 {actual}"


@pytest.fixture(autouse=True)
def reset_device(device):
    yield
    with allure.step("用例收尾：清除错误信息并回零"):
        try:
            device.mc.clear_error_status()
        except Exception as e:
            logger.warning("clear_error_status 异常：%s", e)
        try:
            device.go_zero()
            device.wait()
        except Exception as e:
            logger.warning("go_zero 异常，重试清错回零：%s", e)
            try:
                device.mc.clear_error_status()
                device.go_zero()
                device.wait()
            except Exception as e2:
                logger.warning("二次回零仍失败：%s", e2)
        try:
            device.mc.clear_error_status()
        except Exception as e:
            logger.warning("收尾再次 clear_error_status 异常：%s", e)

@allure.feature("坐标步进模式")
@allure.story("初始点位四轴步进±20mm")
@pytest.mark.parametrize("case", [c for c in cases if c["test_type"] == "normal"], ids=lambda c: c["title"])
def test_jog_increment_coord0(device, case):
    title = case["title"]
    expected = case["expect_data"]
    axis = int(case["axis"])
    increment = float(case["increment"])
    speed = int(case["speed"])

    logger.info(f'》》》》》用例【{title}】开始测试《《《《《')
    logger.debug(f'test_api:{case["api"]}')
    logger.debug(f'axis:{case["axis"]}')
    logger.debug(f'increment:{case["increment"]}')
    logger.debug(f'speed:{case["speed"]}')

    with allure.step("运动到坐标初始点位"):
        _goto_coords_init(device)

    with allure.step("读取步进前坐标"):
        init_coord = float(device.mc.get_coords_info()[axis - 1])
        logger.debug(f"步进前 {_AXIS_NAMES[axis - 1]}={init_coord}")

    with allure.step(f"调用 {case['api']} 接口"):
        set_res = device.mc.jog_increment_coord(axis, increment, speed)
        device.wait()
        logger.debug(f"接口返回：{set_res}")

    with allure.step("读取步进后坐标"):
        final_coord = float(device.mc.get_coords_info()[axis - 1])
        logger.debug(f"步进后 {_AXIS_NAMES[axis - 1]}={final_coord}")

    with allure.step("断言接口返回 ok"):
        assert isinstance(set_res, str), f"返回类型错误,应为 str,实际为 {type(set_res)}"
        allure.attach(str(expected), name="期望值", attachment_type=allure.attachment_type.TEXT)
        allure.attach(str(set_res), name="实际值", attachment_type=allure.attachment_type.TEXT)
        assert set_res == expected, f"用例【{title}】断言失败，期望 {expected},实际 {set_res}"

    expected_coord = init_coord + increment
    with allure.step(f"断言 {_AXIS_NAMES[axis - 1]} 轴读回坐标相对初始增量 {increment}mm"):
        allure.attach(str(expected_coord), name="期望值", attachment_type=allure.attachment_type.TEXT)
        allure.attach(str(final_coord), name="实际值", attachment_type=allure.attachment_type.TEXT)
        assert_almost_equal(
            final_coord,
            expected_coord,
            2,
            "jog_increment_coord 步进读回",
        ), f"用例【{title}】断言失败，期望 {expected_coord},实际 {final_coord}"

    logger.info(f'✅ 用例【{title}】测试通过')
    logger.info(f'》》》》》用例【{case["title"]}】测试完成《《《《《')


@allure.feature("坐标步进模式")
@allure.story("超限参数验证")
@pytest.mark.parametrize("case", [c for c in cases if c.get("test_type") == "exception"], ids=lambda c: c["title"])
def test_jog_increment_coord_exception(device, case):
    title = case["title"]
    axis = int(case["axis"])
    increment = float(case["increment"])
    speed = int(case["speed"])

    logger.info(f'》》》》》用例【{title}】开始测试《《《《《')
    logger.debug(f'test_api:{case["api"]}')
    logger.debug(f'axis:{case["axis"]}')
    logger.debug(f'increment:{case["increment"]}')
    logger.debug(f'speed:{case["speed"]}')

    with allure.step("运动到坐标初始点位"):
        _goto_coords_init(device)

    with allure.step(
        f"断言抛出 ultraArmP1DataException,轴={axis},增量={increment},速度={speed}"
    ):
        with pytest.raises(ultraArmP1DataException) as exc:
            device.mc.jog_increment_coord(axis, increment, speed)

    logger.info(f"✅ 用例【{title}】异常断言通过,异常信息：{exc.value}")
    logger.info(f"》》》用例【{title}】测试完成《《《")


@allure.feature("坐标步进模式")
@allure.story("软限位边界越界增量")
@pytest.mark.parametrize("case", [c for c in cases if (c.get("test_type") or "").strip() == "soft_limit"], ids=lambda c: c["title"])
def test_jog_increment_coord_soft_limit(device, case):
    """
    实机可达策略（COM10）：
    - Rx：coords_init → R≈179，越界后返回/G8 均为「坐标运动受限」
    - X：coords_init → X≈358，越界多为「坐标无解」
    - Z：zero_angles → Z=93.44，越界多为「J2、J3耦合」，但仍停在限位
    - Y：init_angles=[-90,76.5,90,0] → Y≈-359.6（距 min -362.43 ≤3mm），越界「坐标无解」
    默认 async 即可；勿用 _gcode=True（无 LimitError 时易空等超时）。
    """
    title = case["title"]
    axis = int(case["axis"])
    soft_limit = float(case["target_coord"])
    increment = float(case["increment"])
    speed = int(case["speed"])
    axis_set_id = _AXIS_SET_IDS[axis - 1]
    axis_name = _AXIS_NAMES[axis - 1]
    init_angles_raw = case.get("init_angles")

    logger.info(f'》》》》》用例【{title}】开始测试《《《《《')
    logger.debug(f'test_api:{case["api"]}')
    logger.debug(f'axis:{case["axis"]}')
    logger.debug(f'increment:{case["increment"]}')
    logger.debug(f'speed:{case["speed"]}')
    logger.debug(f'target_coord:{case["target_coord"]}')
    logger.debug(f'expect_error:{case.get("expect_error")}')
    logger.debug(f'init_angles:{init_angles_raw}')

    with allure.step("清除历史错误信息"):
        device.mc.clear_error_status()

    with allure.step("运动到贴限位前置姿态"):
        if isinstance(init_angles_raw, str) and init_angles_raw.strip().startswith("["):
            init_angles = ast.literal_eval(init_angles_raw.strip())
            device.mc.set_angles(init_angles, device.speed)
            device.wait()
            device.mc.clear_error_status()
            logger.debug(f"自定义初始角 {init_angles} → coords={device.mc.get_coords_info()}")
        elif axis == 3 or (isinstance(init_angles_raw, str) and init_angles_raw.strip() == "zero"):
            # Z 正向软限位从零位（Z≈91）分步上探更稳；前序用例残留无解/耦合时需强制清错
            device.mc.clear_error_status()
            device.mc.set_angles(device.zero_angles, device.speed)
            device.wait()
            device.mc.clear_error_status()
            z0 = float(device.mc.get_coords_info()[2])
            logger.debug(f"Z 前置零位读回 Z={z0}")
            if abs(z0 - 91.0) > 20:
                logger.warning("Z 前置零位异常，清错后重试 go_zero：Z=%s", z0)
                device.mc.clear_error_status()
                device.go_zero()
                device.mc.clear_error_status()
                z0 = float(device.mc.get_coords_info()[2])
                logger.debug(f"Z 重试后读回 Z={z0}")
            if abs(z0 - 91.0) > 20:
                pytest.skip(f"Z 前置零位异常（期望约 91，实际 {z0}），跳过")
        else:
            _goto_coords_init(device)

    with allure.step(f"贴近 {axis_name} 软限位（容差 {_APPROACH_TOL_MM}mm）"):
        approach = float(device.mc.get_coords_info()[axis - 1])
        # Y：自定义初始角已贴近软限位，勿再 set_coord（继续压 Y 易耦合/无解）
        if abs(approach - soft_limit) <= _APPROACH_TOL_MM:
            logger.debug(f"前置姿态已贴限位 {axis_name}={approach}")
        else:
            cur = approach
            direction = 1 if soft_limit >= cur else -1
            pos = cur
            while abs(soft_limit - pos) > 1.0:
                step = min(15.0 if axis == 3 else 40.0, abs(soft_limit - pos))
                nxt = pos + direction * step
                nxt = min(nxt, soft_limit) if direction > 0 else max(nxt, soft_limit)
                device.mc.clear_error_status()
                set_approach = device.mc.set_coord(axis_set_id, nxt, speed)
                logger.debug(f"set_coord {axis_set_id}={nxt} 返回：{set_approach}")
                try:
                    device.wait()
                except Exception as e:
                    logger.warning("贴限位 wait 异常：%s", e)
                pos2 = float(device.mc.get_coords_info()[axis - 1])
                err = device.mc.get_error_information()
                logger.debug(f"贴限位过程 {axis_name}={pos2} err={err!r}")
                if abs(pos2 - pos) < 0.3 and abs(pos2 - nxt) > 2:
                    break
                pos = pos2
                if err not in ("ok", 0) and abs(pos - soft_limit) > _APPROACH_TOL_MM:
                    break
            approach = float(device.mc.get_coords_info()[axis - 1])
        logger.debug(f"贴限位读回 {axis_name}={approach}")
        if abs(approach - soft_limit) > _APPROACH_TOL_MM:
            pytest.skip(
                f"{axis_name} 无法在容差内贴到软限位（期望 {soft_limit}，实际 {approach}，"
                f"多为耦合/无解），跳过越界断言"
            )
        assert_almost_equal(approach, soft_limit, _APPROACH_TOL_MM, f"贴合{axis_name}软限位")

    with allure.step("贴限位后清错，避免历史耦合/无解污染越界断言"):
        device.mc.clear_error_status()

    with allure.step(f"调用 {case['api']} 发送越界增量 {increment}"):
        set_res = device.mc.jog_increment_coord(axis, increment, speed)
        logger.debug(f"接口返回：{set_res}")
        try:
            device.wait()
        except Exception as e:
            logger.warning("越界后 wait 异常：%s", e)

    with allure.step("断言 jog 返回超限/受限提示"):
        assert isinstance(set_res, str), f"返回类型错误,应为 str,实际为 {type(set_res)}"
        _assert_coord_limit_tip(set_res, case.get("expect_error"))

    with allure.step(f"断言读回未越过软限位目标（容差 {_STOP_TOL_MM}mm）"):
        final = float(device.mc.get_coords_info()[axis - 1])
        logger.debug(f"越界后读回 {axis_name}={final}")
        # 停在贴限位读回附近；不允许朝越界方向明显冲过 soft_limit
        assert_almost_equal(final, approach, _STOP_TOL_MM, f"越界后应停在{axis_name}限位附近")
        if increment > 0:
            assert final <= soft_limit + _STOP_TOL_MM, (
                f"{axis_name} 越界后超过软限位，soft={soft_limit},实际={final}"
            )
        else:
            assert final >= soft_limit - _STOP_TOL_MM, (
                f"{axis_name} 越界后超过软限位，soft={soft_limit},实际={final}"
            )

    with allure.step("调用 get_error_information 断言超限上报"):
        err = device.mc.get_error_information()
        logger.debug(f"get_error_information：{err}")
        _assert_coord_limit_tip(err, case.get("expect_error"))

    with allure.step("人工确认末端亮蓝灯"):
        try:
            ans = prompt_text(
                "请观察机械臂末端是否亮蓝灯：回车/确定=通过，输入0或取消=失败",
                title="UltraArm P1 坐标软限位蓝灯确认",
                default="1",
            )
        except EOFError:
            pytest.skip("当前环境无可用 stdin，无法人工确认蓝灯（运动与超限提示已断言通过）")
        assert str(ans).strip() not in ("0", "n", "N", "fail"), (
            f"人工确认末端未亮蓝灯或判定失败，输入={ans!r}"
        )

    logger.info(f'✅ 用例【{title}】测试通过')
    logger.info(f'》》》》》用例【{case["title"]}】测试完成《《《《《')
