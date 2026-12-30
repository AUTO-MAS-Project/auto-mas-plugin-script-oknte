from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from auto_mas_core import GameEntry
from auto_mas_core.host.config import RefField, UiVisibility

from auto_mas_oknte_adapter import auto_proxy
from auto_mas_oknte_adapter.auto_proxy import AutoProxyTask
from auto_mas_oknte_adapter.client_binding import AccountClientBinding, ClientBinding
from auto_mas_oknte_adapter.config import OkNteConfig, OkNteUserConfig
from tests.support import activate_config, build_worker, create_runtime_tree


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("close", [False, True])
@pytest.mark.parametrize("mode", ["Client", "URL"])
async def test_client_binding_visibility(enabled, close, mode):
    config = await activate_config(
        OkNteConfig(
            game_options={"enabled": enabled, "close_on_finish": close, "type": mode}
        )
    )
    expected = (
        UiVisibility.SHOW
        if mode == "Client" and (enabled or close)
        else UiVisibility.HIDE
    )
    uid = config.users.add(OkNteUserConfig)
    await config.users.commit()
    for entry in (config, config.users[uid]):
        assert entry._ui_visibility("game") == expected
        assert entry._ui_visibility("game", "game_id") == expected


async def test_url_launch_without_client(tmp_path, monkeypatch):
    exe = tmp_path / "ok-nte.exe"
    log = tmp_path / "runtime.log"
    exe.touch()
    log.touch()
    config = await activate_config(
        OkNteConfig(
            Info={"RootPath": tmp_path},
            Script={"ScriptPath": exe, "ConfigPath": tmp_path, "LogPath": log},
            Game={
                "Enabled": True,
                "Type": "URL",
                "LaunchBeforeTask": True,
                "CloseOnFinish": True,
            },
        )
    )
    uid = config.users.add(OkNteUserConfig, payload={"Task": {"TaskIndex": 2}})
    await config.users.commit()
    _, script, user = await create_runtime_tree(
        script_id=str(uuid4()), user_id=str(uid)
    )
    manager = AsyncMock()
    factory = Mock(return_value=manager)
    monkeypatch.setattr(auto_proxy, "ClientProcess", factory)
    worker = build_worker(AutoProxyTask, script, user, config, config.users[uid])
    assert worker.device is None
    factory.assert_called_once_with(device=None)
    assert await worker.check() == "请设置异环游戏 URL"
    config.game_options.url = "nte://launch"
    await config.commit()
    assert await worker.check() == "请设置异环游戏进程名称"
    config.game_options.process_name = "HTGame.exe"
    await config.commit()
    assert await worker.check() is None
    await worker.prepare()

    monkeypatch.setattr(auto_proxy, "has_process_window", AsyncMock(return_value=False))
    ready = AsyncMock()
    monkeypatch.setattr(auto_proxy, "wait_process_window_ready", ready)
    assert "  启动方式: URL 协议" in worker._game_config_summary_lines()
    await worker._mas_launch_game_before_task()
    manager.open_protocol.assert_awaited_once()
    url, target = manager.open_protocol.await_args.args
    assert url == "nte://launch"
    assert target.name == "HTGame.exe"
    ready.assert_awaited_once()
    await worker._kill_game_process()
    manager.kill.assert_awaited_once_with()


class _FakeUrlProcess:
    def __init__(
        self,
        pid: int,
        name: str,
        *,
        create_time: float = 1000.0,
        visible_hwnd: int | None = None,
    ):
        self.pid = pid
        self._name = name
        self._create_time = create_time
        self.visible_hwnd = visible_hwnd
        self._running = True
        self.terminated = 0
        self.killed = 0

    def as_dict(self, *, attrs):
        values = {"name": self._name, "create_time": self._create_time}
        return {attr: values[attr] for attr in attrs}

    def create_time(self) -> float:
        return self._create_time

    def is_running(self) -> bool:
        return self._running

    def terminate(self) -> None:
        self.terminated += 1
        self._running = False

    def kill(self) -> None:
        self.killed += 1
        self._running = False

    def wait(self, timeout=None) -> int:
        return 0


def _patch_scoped_processes(
    monkeypatch,
    procs_getter,
    *,
    scoped_pids: set[int],
    lookup_by_pid=None,
) -> None:
    import psutil
    from app.utils.common.process import manager as process_manager
    from app.utils.common.process import operations as process_operations
    from app.utils.common.process import session as process_session

    monkeypatch.setattr(process_operations, "restricted_session", lambda: 1)
    monkeypatch.setattr(process_session, "restricted_session", lambda: 1)
    monkeypatch.setattr(
        process_session, "process_session", lambda pid: 1 if pid in scoped_pids else 2
    )
    monkeypatch.setattr(
        process_manager, "process_in_scope", lambda pid: pid in scoped_pids
    )
    monkeypatch.setattr(
        process_operations, "process_in_scope", lambda pid: pid in scoped_pids
    )
    monkeypatch.setattr(process_operations.psutil, "process_iter", procs_getter)

    def _get_process(pid: int):
        if lookup_by_pid is not None:
            found = lookup_by_pid(pid)
        else:
            found = next((proc for proc in procs_getter() if proc.pid == pid), None)
        if found is None or not found.is_running():
            raise psutil.NoSuchProcess(pid)
        return found

    monkeypatch.setattr(process_operations.psutil, "Process", _get_process)

    def _main_hwnd(pid: int, *_args, **_kwargs) -> int | None:
        found = next((proc for proc in procs_getter() if proc.pid == pid), None)
        return found.visible_hwnd if found is not None else None

    def _is_visible(hwnd: int) -> bool:
        return any(
            proc.visible_hwnd == hwnd and proc.is_running() for proc in procs_getter()
        )

    monkeypatch.setattr(auto_proxy.window, "get_main_window_handle", _main_hwnd)
    monkeypatch.setattr(auto_proxy.window, "is_visible", _is_visible)


async def test_url_reuse_existing_window_closes_only_bound_scoped_process(
    tmp_path, monkeypatch
):
    from app.utils.common.process import manager as process_manager

    exe = tmp_path / "ok-nte.exe"
    log = tmp_path / "runtime.log"
    exe.touch()
    log.touch()
    config = await activate_config(
        OkNteConfig(
            Info={"RootPath": tmp_path},
            Script={"ScriptPath": exe, "ConfigPath": tmp_path, "LogPath": log},
            Game={
                "Enabled": True,
                "Type": "URL",
                "URL": "nte://launch",
                "ProcessName": "HTGame.exe",
                "LaunchBeforeTask": True,
                "CloseOnFinish": True,
            },
        )
    )
    uid = config.users.add(
        OkNteUserConfig, payload={"Task": {"TaskIndex": 2, "ExitOnFinish": False}}
    )
    await config.users.commit()
    _, script, user = await create_runtime_tree(
        script_id=str(uuid4()), user_id=str(uid)
    )
    await script.set_current_index(0)
    worker = build_worker(AutoProxyTask, script, user, config, config.users[uid])
    assert await worker.check() is None
    await worker.prepare()

    foreign_proc = _FakeUrlProcess(1001, "HTGame.exe", visible_hwnd=101)
    headless_proc = _FakeUrlProcess(2001, "HTGame.exe", visible_hwnd=None)
    session_proc = _FakeUrlProcess(2002, "HTGame.exe", visible_hwnd=202)
    scope = Mock()
    token = process_manager.current_process_scope.set(scope)
    try:
        open_protocol = AsyncMock()
        monkeypatch.setattr(
            process_manager.process_platform.platform_process,
            "open_protocol",
            open_protocol,
        )
        monkeypatch.setattr(
            auto_proxy, "has_process_window", AsyncMock(return_value=True)
        )
        _patch_scoped_processes(
            monkeypatch,
            lambda: [foreign_proc, headless_proc, session_proc],
            scoped_pids={2001, 2002},
        )
        kill_by_path = AsyncMock()
        monkeypatch.setattr(auto_proxy.process, "kill_process", kill_by_path)

        await worker._mas_launch_game_before_task()
        open_protocol.assert_not_awaited()
        assert worker.game_manager is not None
        assert worker.game_manager.target_process is session_proc
        scope.track.assert_not_called()

        await worker._kill_game_process()
        assert session_proc.terminated == 1
        assert session_proc.killed == 0
        assert foreign_proc.terminated == 0
        assert foreign_proc.killed == 0
        assert headless_proc.terminated == 0
        assert headless_proc.killed == 0
        assert worker.game_manager.target_process is None
        kill_by_path.assert_not_awaited()
    finally:
        process_manager.current_process_scope.reset(token)


@pytest.mark.parametrize(
    ("close_on_finish", "expect_closed"),
    [
        pytest.param(True, True, id="close-only-closes-unique-scoped-window"),
        pytest.param(False, False, id="close-off-keeps-existing-window"),
    ],
)
async def test_url_close_on_finish_without_launch_before_task(
    tmp_path, monkeypatch, close_on_finish, expect_closed
):
    from app.utils.common.process import manager as process_manager
    from app.utils.common.process.scope import TaskProcessScope, current_process_scope

    exe = tmp_path / "ok-nte.exe"
    log = tmp_path / "runtime.log"
    exe.touch()
    log.touch()
    config = await activate_config(
        OkNteConfig(
            Info={"RootPath": tmp_path},
            Script={"ScriptPath": exe, "ConfigPath": tmp_path, "LogPath": log},
            Game={
                "Enabled": True,
                "Type": "URL",
                "URL": "",
                "ProcessName": "HTGame.exe",
                "LaunchBeforeTask": False,
                "CloseOnFinish": close_on_finish,
            },
        )
    )
    uid = config.users.add(
        OkNteUserConfig, payload={"Task": {"TaskIndex": 2, "ExitOnFinish": False}}
    )
    await config.users.commit()
    _, script, user = await create_runtime_tree(
        script_id=str(uuid4()), user_id=str(uid)
    )
    await script.set_current_index(0)
    worker = build_worker(AutoProxyTask, script, user, config, config.users[uid])
    assert await worker.check() is None
    await worker.prepare()

    foreign_proc = _FakeUrlProcess(1001, "HTGame.exe", visible_hwnd=101)
    headless_proc = _FakeUrlProcess(2001, "HTGame.exe", visible_hwnd=None)
    session_proc = _FakeUrlProcess(2002, "HTGame.exe", visible_hwnd=202)
    open_protocol = AsyncMock()
    kill_by_path = AsyncMock()
    monkeypatch.setattr(
        process_manager.process_platform.platform_process,
        "create_task_job",
        lambda: None,
    )
    monkeypatch.setattr(
        process_manager.process_platform.platform_process,
        "open_protocol",
        open_protocol,
    )
    monkeypatch.setattr(auto_proxy.process, "kill_process", kill_by_path)
    _patch_scoped_processes(
        monkeypatch,
        lambda: [foreign_proc, headless_proc, session_proc],
        scoped_pids={2001, 2002},
    )

    class _ImmediateMonitor:
        def __init__(self, *_args, **_kwargs):
            pass

        async def start_monitor_file(self, *_args, **_kwargs):
            worker._log_result_key = "success"
            await worker.cur_user_log.set_state(status="Success!")
            worker.wait_event.set()

        async def stop(self):
            pass

    monkeypatch.setattr(auto_proxy, "LogMonitor", _ImmediateMonitor)
    monkeypatch.setattr(
        worker, "skip_on_game_maintenance", AsyncMock(return_value=False)
    )
    monkeypatch.setattr(worker, "watch_game_maintenance", AsyncMock())
    monkeypatch.setattr(worker, "set_oknte", AsyncMock())
    monkeypatch.setattr(worker, "update_config", AsyncMock())
    monkeypatch.setattr(worker, "_kill_oknte_process", AsyncMock(return_value=True))
    monkeypatch.setattr(worker.oknte_process_manager, "open_oknte", AsyncMock())
    monkeypatch.setattr(auto_proxy.asyncio, "sleep", AsyncMock())

    scope = TaskProcessScope()
    token = current_process_scope.set(scope)
    try:
        await worker._run_attempts()
        assert worker.run_complete is True
        await worker.finish()
    finally:
        try:
            await scope.force_close()
        finally:
            current_process_scope.reset(token)

    open_protocol.assert_not_awaited()
    kill_by_path.assert_not_awaited()
    assert (session_proc.terminated > 0) is expect_closed
    assert session_proc.killed == 0
    assert foreign_proc.terminated == 0
    assert foreign_proc.killed == 0
    assert headless_proc.terminated == 0
    assert headless_proc.killed == 0
    if expect_closed:
        assert worker.game_manager is not None
        assert worker.game_manager.target_process is None
    else:
        assert worker.game_manager is None
        assert session_proc.is_running()


async def test_url_close_on_finish_skips_ambiguous_missing_or_reused_pid(
    tmp_path, monkeypatch
):
    exe = tmp_path / "ok-nte.exe"
    log = tmp_path / "runtime.log"
    exe.touch()
    log.touch()
    config = await activate_config(
        OkNteConfig(
            Info={"RootPath": tmp_path},
            Script={"ScriptPath": exe, "ConfigPath": tmp_path, "LogPath": log},
            Game={
                "Enabled": True,
                "Type": "URL",
                "URL": "",
                "ProcessName": "HTGame.exe",
                "LaunchBeforeTask": False,
                "CloseOnFinish": True,
            },
        )
    )
    uid = config.users.add(
        OkNteUserConfig, payload={"Task": {"TaskIndex": 2, "ExitOnFinish": False}}
    )
    await config.users.commit()
    _, script, user = await create_runtime_tree(
        script_id=str(uuid4()), user_id=str(uid)
    )
    await script.set_current_index(0)
    worker = build_worker(AutoProxyTask, script, user, config, config.users[uid])
    assert await worker.check() is None
    await worker.prepare()

    kill_by_path = AsyncMock()
    monkeypatch.setattr(auto_proxy.process, "kill_process", kill_by_path)

    # 1) 仅存在其他会话同名窗口：不绑定、不关闭
    foreign_proc = _FakeUrlProcess(1001, "HTGame.exe", visible_hwnd=101)
    procs: list[_FakeUrlProcess] = [foreign_proc]
    lookup: dict[int, _FakeUrlProcess] = {1001: foreign_proc}
    _patch_scoped_processes(
        monkeypatch,
        lambda: list(procs),
        scoped_pids={2002, 2003},
        lookup_by_pid=lambda pid: lookup.get(pid),
    )
    assert await worker._bind_existing_url_game_process() is False
    await worker._kill_game_process()
    assert foreign_proc.terminated == 0

    # 2) 当前会话存在多个可见同名窗口（匹配不唯一）：不绑定、不关闭
    win_a = _FakeUrlProcess(2002, "HTGame.exe", visible_hwnd=202)
    win_b = _FakeUrlProcess(2003, "HTGame.exe", visible_hwnd=203)
    procs[:] = [foreign_proc, win_a, win_b]
    lookup.update({2002: win_a, 2003: win_b})
    assert await worker._bind_existing_url_game_process() is False
    await worker._kill_game_process()
    assert win_a.terminated == 0
    assert win_b.terminated == 0
    assert foreign_proc.terminated == 0

    # 3) 启动前唯一绑定，但收尾时原进程已退出且 PID 被新进程复用：跳过关闭
    original = _FakeUrlProcess(2002, "HTGame.exe", create_time=1000.0, visible_hwnd=202)
    procs[:] = [foreign_proc, original]
    lookup[2002] = original
    assert await worker._bind_existing_url_game_process() is True
    assert worker.game_manager is not None
    assert worker.game_manager.target_process is original

    reused_pid_proc = _FakeUrlProcess(
        2002, "OtherApp.exe", create_time=2000.0, visible_hwnd=303
    )
    lookup[2002] = reused_pid_proc
    await worker._kill_game_process()
    assert original.terminated == 0
    assert reused_pid_proc.terminated == 0
    assert reused_pid_proc.killed == 0
    assert worker.game_manager.target_process is None
    kill_by_path.assert_not_awaited()


@pytest.mark.parametrize(
    ("close_on_finish", "run_complete", "expect_closed"),
    [
        pytest.param(False, True, False, id="success-keep-game"),
        pytest.param(True, True, True, id="success-close-game"),
        pytest.param(False, False, True, id="failed-or-cancelled-close-game"),
    ],
)
async def test_url_cold_launch_respects_close_on_finish_across_task_scope(
    tmp_path, monkeypatch, close_on_finish, run_complete, expect_closed
):
    import time

    from app.utils.common.process import manager as process_manager
    from app.utils.common.process.scope import TaskProcessScope, current_process_scope

    class _FakeLaunchedProcess:
        def __init__(self, pid: int, name: str, create_time: float):
            self.pid = pid
            self._name = name
            self._create_time = create_time
            self._running = True
            self.terminated = 0
            self.killed = 0

        def as_dict(self, *, attrs):
            values = {"name": self._name, "create_time": self._create_time}
            return {attr: values[attr] for attr in attrs}

        def is_running(self) -> bool:
            return self._running

        def terminate(self) -> None:
            self.terminated += 1
            self._running = False

        def kill(self) -> None:
            self.killed += 1
            self._running = False

        def wait(self, timeout=None) -> int:
            return 0

    exe = tmp_path / "ok-nte.exe"
    log = tmp_path / "runtime.log"
    exe.touch()
    log.touch()
    config = await activate_config(
        OkNteConfig(
            Info={"RootPath": tmp_path},
            Script={"ScriptPath": exe, "ConfigPath": tmp_path, "LogPath": log},
            Game={
                "Enabled": True,
                "Type": "URL",
                "URL": "nte://launch",
                "ProcessName": "HTGame.exe",
                "LaunchBeforeTask": True,
                "CloseOnFinish": close_on_finish,
            },
        )
    )
    uid = config.users.add(
        OkNteUserConfig, payload={"Task": {"TaskIndex": 2, "ExitOnFinish": False}}
    )
    await config.users.commit()
    _, script, user = await create_runtime_tree(
        script_id=str(uuid4()), user_id=str(uid)
    )
    await script.set_current_index(0)
    worker = build_worker(AutoProxyTask, script, user, config, config.users[uid])
    assert await worker.check() is None
    await worker.prepare()

    launched: list[_FakeLaunchedProcess] = []

    async def fake_open_protocol(url: str) -> None:
        assert url == "nte://launch"
        launched.append(_FakeLaunchedProcess(3003, "HTGame.exe", time.time()))

    monkeypatch.setattr(
        process_manager.process_platform.platform_process,
        "create_task_job",
        lambda: None,
    )
    monkeypatch.setattr(
        process_manager.process_platform.platform_process,
        "open_protocol",
        fake_open_protocol,
    )
    monkeypatch.setattr(auto_proxy, "has_process_window", AsyncMock(return_value=False))
    monkeypatch.setattr(
        auto_proxy, "wait_process_window_ready", AsyncMock(return_value=True)
    )
    monkeypatch.setattr(process_manager.psutil, "process_iter", lambda: list(launched))
    monkeypatch.setattr(process_manager, "process_in_scope", lambda pid: pid == 3003)
    monkeypatch.setattr(worker, "_kill_oknte_process", AsyncMock(return_value=True))

    scope = TaskProcessScope()
    token = current_process_scope.set(scope)
    try:
        await worker._mas_launch_game_before_task()
        assert len(launched) == 1
        proc = launched[0]
        assert worker.game_manager is not None
        assert worker.game_manager.target_process is proc
        assert current_process_scope.get() is scope

        worker.run_complete = run_complete
        await worker.finish()
    finally:
        try:
            await scope.force_close()
        finally:
            current_process_scope.reset(token)

    assert (proc.terminated + proc.killed > 0) is expect_closed
    if expect_closed:
        assert proc.terminated == 1
        assert proc.killed == 0
    else:
        assert proc.is_running()


async def test_client_options_and_account_inheritance():
    client = GameEntry.build(payload={"info": {"type": "client"}})
    emulator = GameEntry.build(payload={"info": {"type": "emulator"}})
    await client.activate()
    await emulator.activate()
    for binding in (ClientBinding, AccountClientBinding):
        spec = next(
            item
            for item in binding.model_fields["game_id"].metadata
            if isinstance(item, RefField)
        )
        assert spec.accepts(client)
        assert not spec.accepts(emulator)
        assert spec.default == "-"
        assert ("@parent" in spec.allow_values) == (binding is AccountClientBinding)
        assert spec.on_delete_callback is not None


async def test_client_lookup_and_cleanup_share_the_device(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from app.config import ConfigCollection, config_manager

    from auto_mas_oknte_adapter.expander import OkNteExpander

    games = ConfigCollection.build([GameEntry])
    monkeypatch.setitem(config_manager._collections, "games", games)
    await games.activate()
    a, b = [
        games.add(GameEntry, payload={"info": {"type": "client"}}) for _ in range(2)
    ]
    await games.commit()
    config = await activate_config(
        OkNteConfig.build(
            payload={
                "game": {"game_id": str(a)},
                "Game": {"Enabled": True, "Type": "Client", "CloseOnFinish": True},
            }
        )
    )
    uid = config.users.add(OkNteUserConfig, payload={"game": {"game_id": str(b)}})
    await config.users.commit()
    account = config.users[uid]
    root, script, user = await create_runtime_tree(user_id=str(uuid4()))

    def handle(name):
        exe = tmp_path / name
        exe.touch()
        info = SimpleNamespace(type="client", path=None, launch_path=exe)
        return SimpleNamespace(
            control=SimpleNamespace(config=SimpleNamespace(info=info))
        )

    parent = handle("parent.exe")
    independent = handle("account.exe")
    expander = OkNteExpander(script, config, device=parent)
    assert config.game.game_id == a
    assert account.game.game_id == b
    for target, device in [(b, independent), ("@parent", parent)]:
        account.game.game_id = target
        await account.commit()
        worker = AutoProxyTask(expander, user, account, device=device)
        assert worker._resolve_launcher_path() == device.control.config.info.launch_path
        assert worker.game_manager._device is device

    account.game.game_id = b
    await account.commit()
    account.game.game_id = "-"
    await account.commit()
    assert account.game.game_id == "-"
    kill = AsyncMock()
    monkeypatch.setattr(auto_proxy.process, "kill_process", kill)
    worker = AutoProxyTask(expander, user, account, device=None)
    assert worker.game_manager is None
    assert worker._resolve_launcher_path() is None
    with pytest.raises(RuntimeError, match="请绑定异环客户端"):
        await worker._mas_launch_game_before_task()
    config.game_options.launch_before_task = False
    await config.commit()
    worker = AutoProxyTask(expander, user, account, device=None)
    assert worker.game_manager is None
    await worker._kill_game_process()
    kill.assert_not_awaited()
