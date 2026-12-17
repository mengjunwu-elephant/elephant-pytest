# -*- coding: utf-8 -*-
"""实机扫描 UltraArm P1 关节/坐标软限位可达性（容差 3° / 3mm）。"""
from __future__ import annotations

from settings import UltraArmP1Base

TOL_DEG = 3.0
TOL_MM = 3.0


def log(*args) -> None:
    print(*args, flush=True)


def main() -> None:
    log("connecting...")
    dev = UltraArmP1Base()
    mc = dev.mc
    min_a = list(dev.min_angles)
    max_a = list(dev.max_angles)
    min_c = list(dev.min_coords)
    max_c = list(dev.max_coords)
    log("angles min", min_a)
    log("angles max", max_a)
    log("coords min", min_c)
    log("coords max", max_c)

    results: list[dict] = []

    def clear_home() -> None:
        mc.clear_error_status()
        for ang in ([0, 30, 110, 0], list(dev.zero_angles)):
            mc.clear_error_status()
            mc.set_angles(ang, 35)
            try:
                dev.wait()
            except Exception:
                pass
        mc.clear_error_status()

    def init_coords() -> None:
        mc.set_angles(dev.coords_init_angles, 40)
        try:
            dev.wait()
        except Exception:
            pass

    def init_zero() -> None:
        mc.set_angles(dev.zero_angles, 40)
        try:
            dev.wait()
        except Exception:
            pass

    def init_y_neg() -> None:
        mc.set_angles([-90, 76.5, 90, 0], 35)
        try:
            dev.wait()
        except Exception:
            pass

    def init_y_pos() -> None:
        mc.set_angles([90, 76.5, 90, 0], 35)
        try:
            dev.wait()
        except Exception:
            pass

    def crawl_coord(axis_id: int, set_id: str, target: float, init_fn, step: float = 25.0) -> dict:
        clear_home()
        init_fn()
        mc.clear_error_status()
        pos = float(mc.get_coords_info()[axis_id - 1])
        direction = 1 if target >= pos else -1
        last_err: object = "ok"
        last_ret: object = "ok"
        while abs(target - pos) > 1.0:
            nxt = pos + direction * min(step, abs(target - pos))
            nxt = min(nxt, target) if direction > 0 else max(nxt, target)
            mc.clear_error_status()
            last_ret = mc.set_coord(set_id, nxt, 30)
            try:
                dev.wait()
            except Exception as e:
                last_ret = f"{last_ret}/wait:{e}"
            pos2 = float(mc.get_coords_info()[axis_id - 1])
            last_err = mc.get_error_information()
            if abs(pos2 - pos) < 0.3 and abs(pos2 - nxt) > 2:
                break
            pos = pos2
            if last_err not in ("ok", 0) and abs(pos - target) > TOL_MM:
                break
        got = float(mc.get_coords_info()[axis_id - 1])
        delta = abs(got - float(target))
        status = "可达" if delta <= TOL_MM else "不可达"
        side = "max" if abs(target - max_c[axis_id - 1]) < 0.1 else "min"
        return {
            "kind": "coord",
            "id": set_id,
            "side": side,
            "target": target,
            "got": got,
            "delta": round(delta, 3),
            "ret": last_ret,
            "err": last_err,
            "status": status,
            "coords": mc.get_coords_info(),
        }

    try:
        clear_home()
        log("home", mc.get_angles_info(), mc.get_coords_info())

        # ----- joints -----
        for j in range(1, 5):
            for side, target in (("min", min_a[j - 1]), ("max", max_a[j - 1])):
                log(f"--- probing ANGLE J{j} {side}={target} ---")
                clear_home()
                if j == 2:
                    mc.set_angle(3, 120, 40)
                    try:
                        dev.wait()
                    except Exception:
                        pass
                elif j == 3:
                    mc.set_angle(2, 50, 40)
                    try:
                        dev.wait()
                    except Exception:
                        pass
                mc.clear_error_status()
                ret = mc.set_angle(j, target, 35)
                try:
                    dev.wait()
                except Exception as e:
                    ret = f"{ret}/wait:{e}"
                after = mc.get_angles_info()
                err = mc.get_error_information()
                got = float(after[j - 1])
                delta = abs(got - float(target))
                # 贴限位后偶发非 ok 错误码；以到位为主
                status = "可达" if delta <= TOL_DEG else "不可达"
                row = {
                    "kind": "angle",
                    "id": f"J{j}",
                    "side": side,
                    "target": target,
                    "got": got,
                    "delta": round(delta, 3),
                    "ret": ret,
                    "err": err,
                    "status": status,
                }
                results.append(row)
                log(
                    f"ANGLE J{j} {side}={target} -> got={got:.3f} d={delta:.3f} "
                    f"ret={ret!r} err={err!r} => {status}"
                )

        # ----- coords -----
        coord_jobs = [
            (1, "X", max_c[0], init_coords, 30.0),
            (1, "X", min_c[0], init_coords, 30.0),
            (2, "Y", max_c[1], init_y_pos, 20.0),
            (2, "Y", min_c[1], init_y_neg, 20.0),
            (3, "Z", max_c[2], init_zero, 10.0),
            (3, "Z", min_c[2], init_coords, 20.0),
            (4, "R", max_c[3], init_coords, 40.0),
            (4, "R", min_c[3], init_coords, 40.0),
        ]
        for axis_id, set_id, target, init_fn, step in coord_jobs:
            side0 = "max" if abs(target - max_c[axis_id - 1]) < 0.1 else "min"
            log(f"--- probing COORD {set_id} {side0}={target} ---")
            clear_home()
            init_fn()
            mc.clear_error_status()
            cur = float(mc.get_coords_info()[axis_id - 1])
            if abs(cur - target) <= TOL_MM:
                row = {
                    "kind": "coord",
                    "id": set_id,
                    "side": side0,
                    "target": target,
                    "got": cur,
                    "delta": round(abs(cur - target), 3),
                    "ret": "init_pose",
                    "err": mc.get_error_information(),
                    "status": "可达",
                }
                results.append(row)
                log(
                    f"COORD {set_id} {side0}={target} via init -> got={cur:.3f} "
                    f"d={abs(cur - target):.3f} => 可达"
                )
                continue
            row = crawl_coord(axis_id, set_id, target, init_fn, step=step)
            results.append(row)
            log(
                f"COORD {set_id} {row['side']}={target} -> got={row['got']:.3f} "
                f"d={row['delta']} ret={row['ret']!r} err={row['err']!r} => {row['status']}"
            )

        log("\n======== SUMMARY ========")
        log(f"判定容差: 关节 ±{TOL_DEG}°, 坐标 ±{TOL_MM}mm")
        log("不可达:")
        bad = [r for r in results if r["status"] != "可达"]
        if not bad:
            log("  (无)")
        for r in bad:
            log(
                f"  {r['kind']} {r['id']} {r['side']}: target={r['target']} "
                f"got={r['got']} delta={r['delta']} err={r['err']!r} ret={r['ret']!r}"
            )
        log("可达:")
        for r in results:
            if r["status"] == "可达":
                log(
                    f"  {r['kind']} {r['id']} {r['side']}: target={r['target']} "
                    f"got={r['got']} delta={r['delta']}"
                )

        clear_home()
        log("done home", mc.get_angles_info())
    finally:
        mc.close()
        log("closed")


if __name__ == "__main__":
    main()
