"""Independent client shutdown must retain the host's resource ownership."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from app.config import ConfigCollection, config_manager
from app.core import Config
from app.core.game_manager import _GameManager
from app.models.config.game import GameDeviceEntry, GameEntry
from app.plugin.base.game import DeviceSubscribeError, GameControl
from app.task.game import acquire_configured_device

from auto_mas_oknte_adapter.config import OkNteConfig, OkNteUserConfig
from auto_mas_oknte_adapter.expander import OkNteExpander
from tests.support import activate_config, create_runtime_tree


class InertClientControl(GameControl):
    """Record the vendor boundary; subscriptions and tickets remain real."""

    closes = 0

    async def refresh(self):
        pass

    async def open(self, device_uid, *, ticket):
        raise AssertionError("close-only configuration must not start the game")

    close = show = hide = minimize = maximize = open

    def checked_process(self, uid, *, ticket):
        self.check_subscription(uid, ticket)
        return self

    async def stop_process(self, uid, *, ticket):
        self.check_subscription(uid, ticket)
        self.closes += 1


@pytest.mark.parametrize("binding", ["inherit", "independent", "unbound"])
@pytest.mark.parametrize("close", [True, False])
async def test_close_only_uses_host_ticket(monkeypatch, binding, close):
    games = ConfigCollection.build([GameEntry])
    await games.activate()
    monkeypatch.setitem(config_manager._collections, "games", games)
    monkeypatch.setattr(Config, "GameConfig", games)
    manager = _GameManager()
    monkeypatch.setattr("app.core.GameManager", manager)

    game_uid = games.add(GameEntry, payload={"info": {"type": "client"}})
    await games.commit()
    game = games[game_uid]
    device_uid = game.devices.add(GameDeviceEntry)
    await game.devices.commit()
    control = manager.create_control(config=game, control_class=InertClientControl)
    target = {"game_id": str(game_uid), "device_id": str(device_uid)}
    config = await activate_config(
        OkNteConfig.build(
            payload={
                "game_options": {
                    "enabled": False,
                    "close_on_finish": close,
                    # The stale launch switch must not cause a game launch.
                    "launch_before_task": True,
                },
                "game": target if binding == "inherit" else {},
            }
        )
    )
    account_binding = (
        {"game_id": "@parent"}
        if binding == "inherit"
        else target
        if binding == "independent"
        else {}
    )
    user_uid = config.users.add(OkNteUserConfig, payload={"game": account_binding})
    await config.users.commit()
    account = config.users[user_uid]
    root, script, user = await create_runtime_tree(user_id=str(user_uid))
    parent_ticket, parent_device = await acquire_configured_device(
        config, subscriber_id=root.uid, usage="close-only parent"
    )
    expander = OkNteExpander(script, config, device=parent_device)
    expander._user_config = account
    try:
        assert await expander._prepare_dispatch_device(user)
        device = expander._user_device
        should_close = close and binding != "unbound"
        assert (device is not None) == should_close
        worker = expander.build_worker(user, account, device=device)
        worker._kill_oknte_process = AsyncMock(return_value=True)
        worker._kill_launcher_process = AsyncMock()
        assert worker._game_management_enabled() is False
        assert worker._mas_should_close_game_after_success() is close
        assert worker._mas_should_close_game_on_retry() is close
        assert (worker.game_manager is not None) == should_close
        await worker.kill_managed_process(
            kill_game=worker._mas_should_close_game_after_success()
        )
        worker._kill_oknte_process.assert_awaited_once()
        worker._kill_launcher_process.assert_not_awaited()
        assert control.closes == int(should_close)
        if should_close:
            assert control.device_usage(device_uid)
            assert device.control is control
    finally:
        await expander._finish_dispatch_device()
        if parent_ticket is not None:
            await manager.unsubscribe(parent_ticket)
    assert control.device_usage(device_uid) is None
    if should_close:
        with pytest.raises(DeviceSubscribeError):
            await control.stop_process(device_uid, ticket=device.ticket)


async def test_fresh_unbound_default_keeps_task_usable():
    config = await activate_config(OkNteConfig())
    assert not config.game_options.enabled
    assert config.game_options.close_on_finish
    assert config.game.game_id == "-"
    assert await acquire_configured_device(
        config, subscriber_id=uuid4(), usage="no configured game"
    ) == (None, None)


async def test_legacy_explicit_close_policy_keeps_migrated_client_binding(tmp_path):
    from app.core.config.upgrade import (
        migrate_game_documents,
        migrate_game_parent_bindings,
    )
    from app.utils import io

    script_uid, user_uid = str(uuid4()), str(uuid4())
    launcher = tmp_path / "NTEGame.exe"
    client = tmp_path / "Client" / "HTGame.exe"
    client.parent.mkdir()
    launcher.touch()
    client.touch()
    store = tmp_path / "scripts.yaml"
    io.write_file(
        store,
        {
            "order": [{"uid": script_uid, "type": "OkNteConfig"}],
            "data": {
                script_uid: {
                    "Game": {
                        "Type": "Client",
                        "Enabled": False,
                        "CloseOnFinish": True,
                        "ClosePolicyMigrationVersion": 1,
                        "LaunchBeforeTask": False,
                        "Path": str(launcher),
                    },
                    "UserData": {
                        "order": [{"uid": user_uid, "type": "OkNteUserConfig"}],
                        "data": {user_uid: {}},
                    },
                }
            },
        },
    )
    migrate_game_documents(tmp_path)
    migrate_game_parent_bindings(tmp_path)
    payload = io.read_dict_file(store)["data"][script_uid]
    binding = payload["game"]
    assert binding["game_id"] != "-" and binding["device_id"] != "-"
    game = io.read_dict_file(tmp_path / "games.yaml")["data"][binding["game_id"]]
    assert game["info"]["path"] == str(client)
    assert game["info"]["launch_path"] == str(launcher)
    assert payload["UserData"]["data"][user_uid]["game"]["game_id"] == "@parent"
    from auto_mas_core.host.config import UiVisibility

    config = OkNteConfig.build(payload=payload)
    assert config.game_options.enabled is False
    assert config.game_options.close_on_finish is True
    assert config._ui_visibility("game", "game_id") == UiVisibility.SHOW
