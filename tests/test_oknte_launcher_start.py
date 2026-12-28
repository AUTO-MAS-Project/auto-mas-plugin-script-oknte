"""启动器界面启动（版本校验 / 正在校验 / 正在更新 / 下载）状态机单测。"""

from pathlib import Path
from types import SimpleNamespace

import pytest

from auto_mas_oknte_adapter.tools import launcher_start

_ACTION_BOX = (1500, 920, 260, 60)
_DOWNLOAD_STATUS_BOX = (200, 1000, 800, 30)
_TITLE_BOX = (780, 320, 360, 40)
_BUTTON_BOX = (1040, 490, 100, 40)
_LEFT_BOX = (780, 490, 100, 40)
_NEWS_BOX = (100, 510, 300, 40)
_START = ("开始游戏", _ACTION_BOX)


def _patch_launcher_env(
    monkeypatch,
    *,
    frames: list[tuple[float, list[tuple[str, tuple[int, int, int, int]]]]],
    game_ready_after_start_click: bool = True,
):
    """用虚拟时钟与预设 OCR 帧驱动 start_game_via_launcher。"""
    clock = {"now": 0.0}
    index = {"value": 0}
    clicks: list[tuple[str, tuple[int, int, int, int]]] = []
    logs: list[str] = []
    game_ready = {"value": False}

    def read_texts(_hwnd):
        idx = index["value"]
        if idx < len(frames):
            step, items = frames[idx]
            clock["now"] += step
            index["value"] += 1
            return items
        clock["now"] += 2.0
        return frames[-1][1]

    def click_box(_hwnd, box, **_kwargs):
        # 上一次 read_texts 已推进 index，回看刚消费的那一帧
        consumed = frames[min(index["value"] - 1, len(frames) - 1)][1]
        label = next((text for text, item_box in consumed if item_box == box), "")
        clicks.append((label, box))
        if "".join(label.split()) == "开始游戏" and game_ready_after_start_click:
            game_ready["value"] = True

    monkeypatch.setattr(launcher_start, "IS_WINDOWS", True)
    monkeypatch.setattr(
        launcher_start, "pyautogui", SimpleNamespace(FAILSAFE=True), raising=False
    )
    monkeypatch.setattr(launcher_start, "dismiss_screensaver", lambda: None)
    monkeypatch.setattr(launcher_start, "_wait_launcher_hwnd", lambda *a, **kw: 1001)
    monkeypatch.setattr(launcher_start, "_activate_window", lambda _hwnd: None)
    monkeypatch.setattr(
        launcher_start,
        "_find_game_hwnd",
        lambda *_a, **_kw: 2002 if game_ready["value"] else None,
    )
    monkeypatch.setattr(launcher_start, "_read_texts", read_texts)
    monkeypatch.setattr(launcher_start, "_click_box", click_box)
    monkeypatch.setattr(launcher_start, "_pause", lambda *_a, **_kw: None)
    monkeypatch.setattr(
        launcher_start, "_save_error_screenshot", lambda *_a, **_kw: None
    )
    monkeypatch.setattr(
        launcher_start, "time", SimpleNamespace(monotonic=lambda: clock["now"])
    )
    return clicks, logs, clock


def test_version_check_button_flows_through_preparing_and_download(monkeypatch):
    frames = [
        (0.0, [("版本校验", _ACTION_BOX)]),
        (20.0, [("正在校验", _ACTION_BOX)]),
        (20.0, [("正在更新", _ACTION_BOX)]),
        (
            20.0,
            [
                ("暂停下载", _ACTION_BOX),
                (
                    "资源版本 1.6.7 下载中 22% (131.64M/590.74M) 当前速度 13.16MB/S",
                    _DOWNLOAD_STATUS_BOX,
                ),
            ],
        ),
        (5.0, [("开始游戏", _ACTION_BOX)]),
    ]
    clicks, logs, _ = _patch_launcher_env(monkeypatch, frames=frames)

    assert launcher_start.start_game_via_launcher(
        Path("NTEGame.exe"), on_log=logs.append
    )
    assert [label for label, _ in clicks] == ["版本校验", "开始游戏"]
    assert any("「正在校验」" in line for line in logs)
    assert any("「正在更新」" in line for line in logs)


@pytest.mark.parametrize("preparing_label", ["正在校验", "正在更新"])
def test_preparing_state_extends_deadline_without_download_stall(
    monkeypatch, preparing_label
):
    """无百分比的「正在校验」/「正在更新」持续超过 300s 不应误超时或误补点。"""
    frames = [
        (0.0, [(preparing_label, _ACTION_BOX)]),
        (180.0, [(preparing_label, _ACTION_BOX)]),
        (180.0, [(preparing_label, _ACTION_BOX)]),
        (5.0, [("开始游戏", _ACTION_BOX)]),
    ]
    clicks, logs, _ = _patch_launcher_env(monkeypatch, frames=frames)

    assert launcher_start.start_game_via_launcher(
        Path("NTEGame.exe"), on_log=logs.append
    )
    assert [label for label, _ in clicks] == ["开始游戏"]
    assert sum(1 for line in logs if f"「{preparing_label}」" in line) == 1


def test_version_check_retries_when_swallowed_then_stops_once_preparing(monkeypatch):
    frames = [
        (0.0, [("版本校验", _ACTION_BOX)]),
        (16.0, [("版本校验", _ACTION_BOX)]),
        (20.0, [("正在校验", _ACTION_BOX)]),
        (20.0, [("版本校验", _ACTION_BOX)]),
        (20.0, [("正在更新", _ACTION_BOX)]),
        (5.0, [("开始游戏", _ACTION_BOX)]),
    ]
    clicks, logs, _ = _patch_launcher_env(monkeypatch, frames=frames)

    assert launcher_start.start_game_via_launcher(
        Path("NTEGame.exe"), on_log=logs.append
    )
    assert [label for label, _ in clicks] == ["版本校验", "版本校验", "开始游戏"]


def test_preparing_state_respects_hard_busy_limit_across_missed_ocr(monkeypatch):
    """偶发空 OCR 帧不得重置 busy_since，持续续延仍须触发硬上限。"""
    monkeypatch.setattr(launcher_start, "_BUSY_WAIT_HARD_LIMIT_SECONDS", 60.0)
    monkeypatch.setattr(launcher_start, "_UPDATE_ACTIVE_GRACE_SECONDS", 30.0)
    frames = [
        (0.0, [("正在校验", _ACTION_BOX)]),
        (20.0, [("正在校验", _ACTION_BOX)]),
        (5.0, []),
        (20.0, [("正在校验", _ACTION_BOX)]),
        (20.0, [("正在校验", _ACTION_BOX)]),
    ]
    _, _, clock = _patch_launcher_env(monkeypatch, frames=frames)

    with pytest.raises(RuntimeError, match="启动器「正在校验」超出"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clock["now"] == 65.0


def test_launch_timeout_does_not_inherit_update_deadline(monkeypatch):
    """更新完成后恢复「开始游戏」，启动超时应按启动阶段重算而非沿用 2 小时。"""
    monkeypatch.setattr(launcher_start, "_START_GAME_TIMEOUT", 60)
    frames = [
        (0.0, [("版本校验", _ACTION_BOX)]),
        (10.0, [("正在校验", _ACTION_BOX)]),
        (10.0, [("开始游戏", _ACTION_BOX)]),
        (20.0, []),
    ]
    clicks, _, clock = _patch_launcher_env(
        monkeypatch, frames=frames, game_ready_after_start_click=False
    )

    with pytest.raises(RuntimeError, match="等待异环游戏窗口超时"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert [label for label, _ in clicks] == ["版本校验", "开始游戏"]
    assert clock["now"] < 120.0


def test_upgrade_requires_dialog_context_and_clicks_only_once(monkeypatch):
    button = ("立即 体验", _BUTTON_BOX)
    title = ("全新 启动器现已推出", _TITLE_BOX)
    frames = [
        (0, [("立即体验", _LEFT_BOX), ("全新启动器", _NEWS_BOX)]),
        (2, [title, ("立即体验", _NEWS_BOX), ("点击立即体验", _BUTTON_BOX), _START]),
        (2, [title, button, _START]),
        (2, [title, button, _START]),
        (2, [_START]),
    ]
    clicks, _, _ = _patch_launcher_env(monkeypatch, frames=frames)
    assert launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [button, _START]


@pytest.mark.parametrize("message", ["更新 已完成，请重启", "请重新 启动游戏！"])
def test_restart_waits_for_dialog_confirm_before_reacquiring(monkeypatch, message):
    confirm = ("确 定", _BUTTON_BOX)
    context = [(message, _TITLE_BOX), ("提示", (920, 250, 80, 30)), _START]
    frames = [
        (0, [(message, _NEWS_BOX), confirm]),
        (2, [*context, ("确定", _NEWS_BOX), ("忽略", _LEFT_BOX)]),
        (2, [*context, ("确定", _LEFT_BOX), confirm]),
        (2, [_START]),
    ]
    clicks, _, _ = _patch_launcher_env(monkeypatch, frames=frames)
    activated = []
    handles = iter([1001, 1002])
    monkeypatch.setattr(
        launcher_start, "_wait_launcher_hwnd", lambda *a, **kw: next(handles)
    )
    monkeypatch.setattr(launcher_start, "_activate_window", activated.append)
    assert launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert activated == [1001, 1002]
    assert clicks == [confirm, _START]


@pytest.mark.parametrize("label", ["确 定", "忽 略"])
def test_unknown_prompt_blocks_clicking_start_and_acceptance(monkeypatch, label):
    title = ("提 示", _TITLE_BOX)
    button = (label, _BUTTON_BOX)
    frames = [
        (0, [title, ("未知提示，请人工处理", (580, 400, 720, 40)), button, _START]),
    ]
    clicks, _, _ = _patch_launcher_env(monkeypatch, frames=frames)
    with pytest.raises(RuntimeError, match="未识别的提示"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == []


@pytest.mark.parametrize(
    "state", [("暂停 下载", _ACTION_BOX), ("资源 下载 中", _DOWNLOAD_STATUS_BOX)]
)
def test_download_uses_only_bar_progress_for_stall(monkeypatch, state):
    frames = [
        (
            step,
            [
                state,
                (f"剩余 00:{index:02} 12 mb/s", _DOWNLOAD_STATUS_BOX),
                (f"{index}%", _NEWS_BOX),
            ],
        )
        for index, step in enumerate([0, 100, 100, 100])
    ]
    _, _, clock = _patch_launcher_env(monkeypatch, frames=frames)
    with pytest.raises(RuntimeError, match="下载长时间无进展"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clock["now"] == 300


def test_progress_number_before_countdown_and_spaced_colon_handling():
    base = launcher_start._download_progress_texts(
        [("总计 200 mb 已下载 100 00:40:45", _DOWNLOAD_STATUS_BOX)]
    )
    spaced = launcher_start._download_progress_texts(
        [("总计 200 mb 已下载 100 00 : 41", _DOWNLOAD_STATUS_BOX)]
    )
    fullwidth = launcher_start._download_progress_texts(
        [("总计 200 mb 已下载 100 00：40", _DOWNLOAD_STATUS_BOX)]
    )
    advanced = launcher_start._download_progress_texts(
        [("总计 200 mb 已下载 101 00:40:45", _DOWNLOAD_STATUS_BOX)]
    )
    assert base == spaced == fullwidth
    assert advanced != base


def test_split_download_progress_prevents_stall(monkeypatch):
    frames = [
        (step, [("下载中", _DOWNLOAD_STATUS_BOX), (progress, (1100, 990, 100, 30))])
        for step, progress in [(0, "10 mb"), (200, "20 mb"), (200, "30 mb")]
    ]
    clicks, _, _ = _patch_launcher_env(monkeypatch, frames=[*frames, (2, [_START])])
    assert launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [_START]


def test_news_and_long_labels_do_not_extend_initial_timeout(monkeypatch):
    noise = [
        ("下载中 88%", _NEWS_BOX),
        ("暂停下载", _DOWNLOAD_STATUS_BOX),
        ("如何暂停下载", _ACTION_BOX),
        ("正在更新公告", _ACTION_BOX),
        ("版本更新", _ACTION_BOX),
        ("版本校验失败", _ACTION_BOX),
        ("开始游戏指南", _ACTION_BOX),
        ("开始游戏", _NEWS_BOX),
    ]
    clicks, _, clock = _patch_launcher_env(monkeypatch, frames=[(0, noise)])
    with pytest.raises(RuntimeError, match="等待异环游戏窗口超时"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert not clicks
    assert clock["now"] == launcher_start._FIND_BUTTON_TIMEOUT


def test_spaced_action_labels_and_preparing_priority(monkeypatch):
    update = ("更 新", _ACTION_BOX)
    start = ("开 始\t游戏", _ACTION_BOX)
    frames = [(0, [update]), (16, [("正在 更新", _ACTION_BOX), _START]), (2, [start])]
    clicks, _, _ = _patch_launcher_env(monkeypatch, frames=frames)
    assert launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [update, start]


# User-reported LauncherUi compatibility warning (OCR lines at 1080p).
_RTSS_TITLE = ("提示", (900, 255, 90, 40))
_RTSS_BODY = [
    ("检测到MSI Afterburner/RTSS(RTSHooks64.dll)可能与游戏", (590, 345, 740, 32)),
    ("产生冲突。请关闭MSI Afterburner/RTSS（微星小飞机）", (605, 385, 700, 32)),
    ("后重新启动游戏。", (795, 425, 330, 32)),
]
_RTSS_CONFIRM = ("确定", _BUTTON_BOX)
_RTSS_IGNORE = ("忽略", _LEFT_BOX)
_RTSS_DIALOG = [_RTSS_TITLE, *_RTSS_BODY, _RTSS_IGNORE, _RTSS_CONFIRM, _START]


def _rtss_flow(monkeypatch, frames, *, ready=False, hwnd=1001):
    clicks, logs, clock = _patch_launcher_env(
        monkeypatch, frames=frames, game_ready_after_start_click=False
    )
    monkeypatch.setattr(launcher_start, "_find_process_hwnd", lambda *_a, **_kw: hwnd)
    monkeypatch.setattr(
        launcher_start,
        "_find_game_hwnd",
        lambda *_a, **_kw: 2002 if ready and clicks.count(_START) == 2 else None,
    )
    handles = []
    monkeypatch.setattr(
        launcher_start,
        "_wait_launcher_hwnd",
        lambda *_a, **_kw: handles.append(1001) or 1001,
    )
    return clicks, logs, clock, handles


def test_rtss_acknowledge_then_retry_start_not_update_restart(monkeypatch):
    clicks, logs, _, handles = _rtss_flow(
        monkeypatch, [(0, [_START]), (2, _RTSS_DIALOG), (2, [_START])], ready=True
    )
    assert launcher_start.start_game_via_launcher(
        Path("NTEGame.exe"), on_log=logs.append
    )
    assert clicks == [_START, _RTSS_CONFIRM, _START]
    assert handles == [1001]
    assert not any("启动器更新完成" in line for line in logs)


def test_rtss_warning_reappears_after_retry_stops(monkeypatch):
    clicks, _, _, _ = _rtss_flow(
        monkeypatch,
        [(0, [_START]), (2, _RTSS_DIALOG), (2, [_START]), (2, _RTSS_DIALOG)],
    )
    with pytest.raises(RuntimeError, match="RTSS.*再次"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [_START, _RTSS_CONFIRM, _START]


def test_rtss_only_ignore_button_does_not_accept(monkeypatch):
    dialog = [item for item in _RTSS_DIALOG if item != _RTSS_CONFIRM]
    clicks, _, _, _ = _rtss_flow(monkeypatch, [(0, [_START]), (2, dialog)])
    with pytest.raises(RuntimeError, match="RTSS"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [_START]


def test_rtss_confirm_still_visible_never_clicked_again(monkeypatch):
    clicks, _, _, _ = _rtss_flow(monkeypatch, [(0, [_START]), (2, _RTSS_DIALOG)])
    with pytest.raises(RuntimeError, match="RTSS"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [_START, _RTSS_CONFIRM]


def test_rtss_retry_no_game_does_not_repeat_start(monkeypatch):
    clicks, _, _, _ = _rtss_flow(
        monkeypatch, [(0, [_START]), (2, _RTSS_DIALOG), (2, [_START])]
    )
    with pytest.raises(RuntimeError, match="RTSS"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [_START, _RTSS_CONFIRM, _START]


def test_unrelated_consent_warning_containing_restart_not_clicked(monkeypatch):
    dialog = [
        _RTSS_TITLE,
        ("请阅读并同意协议后重新启动游戏", (620, 385, 670, 32)),
        _RTSS_IGNORE,
        _RTSS_CONFIRM,
        _START,
    ]
    clicks, _, _, _ = _rtss_flow(monkeypatch, [(0, [_START]), (2, dialog)])
    with pytest.raises(RuntimeError, match="提示"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [_START]


def test_rtss_warn_captured_for_different_launcher_handle_no_acknowledgement(
    monkeypatch,
):
    clicks, _, _, _ = _rtss_flow(
        monkeypatch, [(0, [_START]), (2, _RTSS_DIALOG)], hwnd=1234
    )
    with pytest.raises(RuntimeError, match="启动器"):
        launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert clicks == [_START]


def test_rtss_title_ocr_miss_does_not_click_through_warning(monkeypatch):
    partial = [_RTSS_BODY[0], _RTSS_CONFIRM, _START]
    clicks, _, _, _ = _rtss_flow(
        monkeypatch,
        [(0, [_START]), (2, _RTSS_DIALOG), (2, partial), (2, [_START])],
        ready=True,
    )
    original = launcher_start._read_texts
    seen = []

    def read(hwnd):
        items = original(hwnd)
        seen.append(items)
        if items == [_START] and len(seen) == 4:
            assert clicks == [_START, _RTSS_CONFIRM]
        return items

    monkeypatch.setattr(launcher_start, "_read_texts", read)
    assert launcher_start.start_game_via_launcher(Path("NTEGame.exe"))
    assert len(seen) == 4
    assert clicks == [_START, _RTSS_CONFIRM, _START]
