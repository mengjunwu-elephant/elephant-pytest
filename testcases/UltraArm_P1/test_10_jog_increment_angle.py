import time
import pytest
import allure
from pymycobot.error import ultraArmP1DataException

from common1 import logger
from common1.operator_input import prompt_text
from common1.test_data_handler import get_test_data_from_excel
from common1.assert_utils import assert_almost_equal
from settings import UltraArmP1Base

# 从 Excel 读取测试数据
cases = get_test_data_from_excel(UltraArmP1Base.TEST_DATA_FILE, "jog_increment_angle")

_APPROACH_TOL_DEG = 10
_STOP_TOL_DEG = 1


def _is_tbd(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip().upper() in ("", "TBD"))


def _assert_limit_tip(actual, expect) -> None:
    """断言越界提示。实机：LimitError 多出现在 jog 返回值（_gcode=True），G8 常仍为 ok。"""
    allure.attach(str(expect), name="期望超限提示", attachment_type=allure.attachment_type.TEXT)
    allure.attach(str(actual), name="实际超限提示", attachment_type=allure.attachment_type.TEXT)
    if _is_tbd(expect):
        assert actual not in (0, "ok", None, -1, 1), f"期望已提示超限，实际={actual!r}"
        if isinstance(actual, str):
            assert ("超限" in actual) or ("limit" in actual.lower()) or ("受限" in actual), (
                f"返回未体现超限，实际={actual!r}"
            )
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
        device.go_zero()
        device.wait()

@allure.feature("关节步进模式")
@allure.story("正确设置jog_increment_angle")
@pytest.mark.parametrize("case", [c for c in cases if c["test_type"] == "normal"], ids=lambda c: c["title"])
def test_jog_increment_angle0(device, case):
    title = case["title"]
    expected = case["expect_data"]
    joint = case["joint"]

    logger.info(f'》》》》》用例【{title}】开始测试《《《《《')
    logger.debug(f'test_api:{case["api"]}')
    logger.debug(f'joint:{case["joint"]}')
    logger.debug(f'increment:{case["increment"]}')
    logger.debug(f'speed:{case["speed"]}')
    logger.debug(f'target_angle:{case["target_angle"]}')

    with allure.step(f"调整关节角度，避免耦合"):
        if joint == 2:
            device.mc.set_angle(3,120,device.speed)
            device.wait()
        elif joint == 3:
            device.mc.set_angle(2,50,device.speed)
            device.wait()
        elif joint == 3 and case["increment"] == -30:
            device.mc.set_angle(3,150,device.speed)
            device.wait()

    with allure.step(f"调用 {case['api']} 接口"):
        set_res = device.mc.jog_increment_angle(case["joint"],case["increment"],case["speed"])
        device.wait()
        logger.debug(f"接口返回：{set_res}")

    with allure.step(f'调用 get_angle 接口'):
        get_res = device.mc.get_angles_info()[case["joint"]-1]
        logger.debug(f"接口返回：{get_res}")

    with allure.step("断言返回值类型为 str"):
        assert isinstance(set_res, str), f"返回类型错误,应为{type(expected)},实际为 {type(set_res)}"

    with allure.step("断言接口返回结果"):
        allure.attach(str(expected), name="期望值", attachment_type=allure.attachment_type.TEXT)
        allure.attach(str(set_res), name="实际值", attachment_type=allure.attachment_type.TEXT)
        assert set_res == expected, f"用例【{title}】断言失败，期望 {expected},实际 {set_res}"

    with allure.step("断言 get_angle 返回值"):
        allure.attach(str(case["target_angle"]), name="期望值", attachment_type=allure.attachment_type.TEXT)
        allure.attach(str(get_res), name="实际值", attachment_type=allure.attachment_type.TEXT)
        assert_almost_equal(get_res, case["target_angle"], 1,'正确设置jog_increment_angle'), f"用例【{title}】断言失败，期望 {case['target_angle']},实际 {get_res}"

    logger.info(f'✅ 用例【{title}】测试通过')
    logger.info(f'》》》》》用例【{case["title"]}】测试完成《《《《《')

@allure.feature("点动控制关节")
@allure.story("超限参数验证")
@pytest.mark.parametrize("case", [c for c in cases if c.get("test_type") == "exception"], ids=lambda c: c["title"])
def test_jog_increment_angle_exception(device, case):
    title = case["title"]
    expected = case["expect_data"]

    logger.info(f'》》》》》用例【{title}】开始测试《《《《《')
    logger.debug(f'test_api:{case["api"]}')
    logger.debug(f'joint:{case["joint"]}')
    logger.debug(f'increment:{case["increment"]}')
    logger.debug(f'speed:{case["speed"]}')

    with allure.step(f"断言抛出 ultraArmP1DataException,关节为{case['joint']},增量为{case['increment']}, 速度为{case['speed']}"):
        with pytest.raises(ultraArmP1DataException) as exc:
            device.mc.jog_increment_angle(case["joint"],case["increment"], case["speed"])

    logger.info(f"✅ 用例【{title}】异常断言通过,异常信息：{exc.value}")
    logger.info(f"》》》用例【{title}】测试完成《《《")


@allure.feature("关节步进模式")
@allure.story("软限位边界越界增量")
@pytest.mark.parametrize("case", [c for c in cases if (c.get("test_type") or "").strip() == "soft_limit"], ids=lambda c: c["title"])
def test_jog_increment_angle_soft_limit(device, case):
    title = case["title"]
    joint = int(case["joint"])
    soft_limit = float(case["target_angle"])
    increment = float(case["increment"])
    speed = int(case["speed"])
    expected = case["expect_data"]

    logger.info(f'》》》》》用例【{title}】开始测试《《《《《')
    logger.debug(f'test_api:{case["api"]}')
    logger.debug(f'joint:{case["joint"]}')
    logger.debug(f'increment:{case["increment"]}')
    logger.debug(f'speed:{case["speed"]}')
    logger.debug(f'target_angle:{case["target_angle"]}')
    logger.debug(f'expect_error:{case.get("expect_error")}')

    with allure.step("清除历史错误信息"):
        device.mc.clear_error_status()

    with allure.step("调整关节角度，避免耦合"):
        if joint == 2:
            device.mc.set_angle(3, 120, device.speed)
            device.wait()
        elif joint == 3:
            device.mc.set_angle(2, 50, device.speed)
            device.wait()

    with allure.step(f"set_angle 到软限位附近（容差 {_APPROACH_TOL_DEG}°）"):
        device.mc.set_angle(joint, soft_limit, speed)
        device.wait()
        approach = float(device.mc.get_angles_info()[joint - 1])
        logger.debug(f"贴限位读回：{approach}")
        assert_almost_equal(approach, soft_limit, _APPROACH_TOL_DEG, "贴合关节软限位")

    with allure.step(
        f"调用 {case['api']}(_gcode=True) 发送越界增量 {increment}（默认 async 会吞掉 LimitError）"
    ):
        # 实机：默认 _async=True 在已贴限位时 MainMoving=0 直接返回 ok，LimitError 读不到；
        # _gcode=True 可稳定收到 $LimitError → 「Jn关节超限」。
        set_res = device.mc.jog_increment_angle(joint, increment, speed, _gcode=True)
        logger.debug(f"接口返回：{set_res}")
        try:
            device.wait()
        except Exception as e:
            logger.warning("越界后 wait 异常（可忽略若已停限位）：%s", e)

    with allure.step("断言 jog 返回超限提示"):
        assert isinstance(set_res, str), f"返回类型错误,应为 str,实际为 {type(set_res)}"
        _assert_limit_tip(set_res, case.get("expect_error"))
        allure.attach(str(expected), name="expect_data(参考)", attachment_type=allure.attachment_type.TEXT)

    with allure.step(f"断言读回停在软限位（容差 {_STOP_TOL_DEG}°）"):
        final = float(device.mc.get_angles_info()[joint - 1])
        logger.debug(f"越界后读回：{final}")
        assert_almost_equal(final, soft_limit, _STOP_TOL_DEG, "越界后应停在软限位")

    with allure.step("记录 get_error_information（实机关节越界时 G8 常仍为 ok）"):
        err = device.mc.get_error_information()
        logger.debug(f"get_error_information：{err}")
        allure.attach(str(err), name="get_error_information", attachment_type=allure.attachment_type.TEXT)

    with allure.step("人工确认末端亮蓝灯"):
        try:
            ans = prompt_text(
                "请观察机械臂末端是否亮蓝灯：回车/确定=通过，输入0或取消=失败",
                title="UltraArm P1 软限位蓝灯确认",
                default="1",
            )
        except EOFError:
            pytest.skip("当前环境无可用 stdin，无法人工确认蓝灯（运动与超限提示已断言通过）")
        assert str(ans).strip() not in ("0", "n", "N", "fail"), (
            f"人工确认末端未亮蓝灯或判定失败，输入={ans!r}"
        )

    logger.info(f'✅ 用例【{title}】测试通过')
    logger.info(f'》》》》》用例【{case["title"]}】测试完成《《《《《')
