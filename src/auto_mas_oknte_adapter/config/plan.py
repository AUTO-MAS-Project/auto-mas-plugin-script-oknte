#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2025-2026 AUTO-MAS Team
#   This file is part of AUTO-MAS.
#   AUTO-MAS is free software: you can redistribute it and/or modify
#   it under the terms of the GNU Affero General Public License as
#   published by the Free Software Foundation, either version 3 of
#   the License, or (at your option) any later version.
#   AUTO-MAS is distributed in the hope that it will be useful,
#   but WITHOUT ANY WARRANTY; without even the implied warranty
#   of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See
#   the GNU Affero General Public License for more details.
#   You should have received a copy of the GNU Affero General Public License
#   along with AUTO-MAS. If not, see <https://www.gnu.org/licenses/>.
#   Contact: DLmaster_361@163.com

"""OK-NTE 计划表配置与专项计划 key。"""

from __future__ import annotations

import calendar
from datetime import datetime
from typing import Annotated, Any, Literal

from auto_mas_core import PlanEntry
from auto_mas_core.host.config import (
    ConfigGroup,
    legacy,
)
from auto_mas_core.host.utils import constants as _utils_constants
from pydantic import BaseModel, Field, field_validator, model_validator

PLAN_ROTATE_DAYS_MAX = 31
WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
ROTATION_DAYS = tuple(f"Day{i}" for i in range(1, PLAN_ROTATE_DAYS_MAX + 1))


class OkNtePlanKey(BaseModel):
    """当天日常配置覆写；快捷与详细编辑共享同一份原生参数。"""

    configs: dict[str, dict[str, Any]] = Field(
        default_factory=lambda: {
            "DailyRoutineTask.json": {
                "Routine Items": [
                    {"id": "daily_anomaly", "enabled": True},
                    {"id": "daily_anomaly_hunter", "enabled": False},
                ]
            },
            "DailyRoutineTaskConfigs.json": {
                "daily_anomaly": {
                    "目标消耗体力": 180,
                    "任务类型": "经验与甲硬币",
                    "具体奖励目标": "角色经验",
                    "异能材料序号": 1,
                    "弧盘材料序号": 1,
                    "空幕序号": 1,
                    "循环模式": "停用",
                },
                "daily_anomaly_hunter": {"目标消耗体力": 180, "追猎目标": "音霸魔王"},
            },
        }
    )

    @field_validator("configs")
    @classmethod
    def validate_daily_files(cls, value: dict[str, dict[str, Any]]):
        if set(value) - {"DailyRoutineTask.json", "DailyRoutineTaskConfigs.json"}:
            raise ValueError("日常计划仅支持日常任务配置")
        return value


class PlanDaysConfig(PlanEntry):
    """计划槽位以星期和 DayN 配置分组保存，按当前模式选择生效槽位。"""

    @staticmethod
    def day_group_of(day: str) -> str | None:
        if day in calendar.day_name:
            return day
        if day.isdigit() and 1 <= int(day) <= PLAN_ROTATE_DAYS_MAX:
            return f"Day{int(day)}"
        return None

    def rotate_days(self) -> int:
        return self.info.rotate_days

    def rotate_group(self, now: datetime) -> str:
        return f"Day{now.date().toordinal() % self.rotate_days() + 1}"

    def current_group(self, now: datetime) -> str:
        mode = self.info.mode
        if mode == "ALL":
            return "ALL"
        if mode == "Weekly":
            return now.strftime("%A")
        if mode == "Rotate":
            return self.rotate_group(now)
        raise ValueError("非法的计划表模式")


_LEGACY_KEY_FIELDS = {"Configs": "configs"}


class OkNtePlanConfig(PlanDaysConfig):
    """按北京时间 05:00 切日，叠加当日任务设置。"""

    def current_group(self, now: datetime) -> str:
        # 异环按北京时间凌晨五点切日，周计划和多天轮换使用同一边界。
        return super().current_group(now.astimezone(_utils_constants.UTC3))

    def get_current_key(self) -> dict[str, Any]:
        key = getattr(
            self,
            self.slot_field(self.current_group(datetime.now(tz=_utils_constants.UTC3))),
        ).key
        return key.model_dump(exclude_none=True)

    class DayFields(ConfigGroup):
        key: OkNtePlanKey = Field(
            default_factory=OkNtePlanKey, description="体力计划参数"
        )

    all: DayFields = Field(default_factory=DayFields)
    monday: DayFields = Field(default_factory=DayFields)
    tuesday: DayFields = Field(default_factory=DayFields)
    wednesday: DayFields = Field(default_factory=DayFields)
    thursday: DayFields = Field(default_factory=DayFields)
    friday: DayFields = Field(default_factory=DayFields)
    saturday: DayFields = Field(default_factory=DayFields)
    sunday: DayFields = Field(default_factory=DayFields)
    day_1: DayFields = Field(default_factory=DayFields)
    day_2: DayFields = Field(default_factory=DayFields)
    day_3: DayFields = Field(default_factory=DayFields)
    day_4: DayFields = Field(default_factory=DayFields)
    day_5: DayFields = Field(default_factory=DayFields)
    day_6: DayFields = Field(default_factory=DayFields)
    day_7: DayFields = Field(default_factory=DayFields)
    day_8: DayFields = Field(default_factory=DayFields)
    day_9: DayFields = Field(default_factory=DayFields)
    day_10: DayFields = Field(default_factory=DayFields)
    day_11: DayFields = Field(default_factory=DayFields)
    day_12: DayFields = Field(default_factory=DayFields)
    day_13: DayFields = Field(default_factory=DayFields)
    day_14: DayFields = Field(default_factory=DayFields)
    day_15: DayFields = Field(default_factory=DayFields)
    day_16: DayFields = Field(default_factory=DayFields)
    day_17: DayFields = Field(default_factory=DayFields)
    day_18: DayFields = Field(default_factory=DayFields)
    day_19: DayFields = Field(default_factory=DayFields)
    day_20: DayFields = Field(default_factory=DayFields)
    day_21: DayFields = Field(default_factory=DayFields)
    day_22: DayFields = Field(default_factory=DayFields)
    day_23: DayFields = Field(default_factory=DayFields)
    day_24: DayFields = Field(default_factory=DayFields)
    day_25: DayFields = Field(default_factory=DayFields)
    day_26: DayFields = Field(default_factory=DayFields)
    day_27: DayFields = Field(default_factory=DayFields)
    day_28: DayFields = Field(default_factory=DayFields)
    day_29: DayFields = Field(default_factory=DayFields)
    day_30: DayFields = Field(default_factory=DayFields)
    day_31: DayFields = Field(default_factory=DayFields)

    class InfoFields(PlanEntry.Info):
        name: Annotated[str, legacy(group="Info", name="Name")] = Field(
            default="新 OkNte 计划表", description="计划表名称"
        )
        mode: Annotated[
            Literal["ALL", "Weekly", "Rotate"], legacy(group="Info", name="Mode")
        ] = Field(default="Weekly", description="计划模式")
        rotate_days: Annotated[int, legacy(group="Info", name="RotateDays")] = Field(
            default=7, ge=1, le=31, description="轮换天数"
        )

    info: InfoFields = Field(default_factory=InfoFields)

    @staticmethod
    def slot_field(day: str) -> str:
        """排期接口使用原有日期标识，配置分组统一使用小写。"""
        return "day_" + day[3:] if day.startswith("Day") else day.lower()

    @model_validator(mode="before")
    @classmethod
    def normalize_payload(cls, payload):
        """旧版日期分组与 Days 均可读取，原生 JSON 内部字段保持原样。"""
        if not isinstance(payload, dict):
            return payload
        data = dict(payload)
        days = data.pop("Days", None)
        if isinstance(days, dict):
            for day, value in days.items():
                group = (
                    "ALL"
                    if day == "ALL"
                    else cls.day_group_of(str(day).removeprefix("Day"))
                )
                if group is not None:
                    data.setdefault(group, value)
        for day in ("ALL", *calendar.day_name, *(f"Day{i}" for i in range(1, 32))):
            group = cls.slot_field(day)
            if day in data:
                data.setdefault(group, data.pop(day))
            slot = data.get(group)
            if not isinstance(slot, dict):
                continue
            slot = data[group] = dict(slot)
            if "Key" in slot:
                slot.setdefault("key", slot.pop("Key"))
            if isinstance(slot.get("key"), dict):
                key = slot["key"] = dict(slot["key"])
                for old, current in _LEGACY_KEY_FIELDS.items():
                    if old in key:
                        key.setdefault(current, key.pop(old))
        return data

    async def _activate_from_payload(self, payload, *, regenerate_uuids=False):
        await super()._activate_from_payload(
            self.normalize_payload(payload), regenerate_uuids=regenerate_uuids
        )
