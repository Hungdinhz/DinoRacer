"""
Upgrades & Store Packs Registry - Xưởng Nâng Cấp Vĩnh Viễn (Meta-Progression Lv.0 -> Lv.5)
và Danh mục Gói Thương Mại (Hybrid Casual: Starter Pack, Remove Ads, Gem Bundles).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UpgradeSpec:
    id: str
    name_key: str
    desc_key: str
    max_level: int
    costs: tuple[int, ...]          # Chi phí Xu cho từng cấp 1..max_level
    per_level_value: float
    accent_color: tuple[int, int, int]


UPGRADE_CATALOG: tuple[UpgradeSpec, ...] = (
    UpgradeSpec(
        id="max_hp",
        name_key="upg_max_hp",
        desc_key="upg_max_hp_desc",
        max_level=5,
        costs=(80, 160, 260, 420, 650),
        per_level_value=0.4,        # +1 Tim thực tế ở Lv.2 (+1) và Lv.5 (+2 -> tổng 5 Tim!)
        accent_color=(245, 85, 105),
    ),
    UpgradeSpec(
        id="skill_charge",
        name_key="upg_skill_charge",
        desc_key="upg_skill_charge_desc",
        max_level=5,
        costs=(70, 140, 230, 360, 520),
        per_level_value=0.12,       # +12% tốc độ hồi Skill / cấp
        accent_color=(95, 225, 255),
    ),
    UpgradeSpec(
        id="boss_damage",
        name_key="upg_boss_damage",
        desc_key="upg_boss_damage_desc",
        max_level=5,
        costs=(75, 150, 250, 390, 580),
        per_level_value=0.15,       # +15% sát thương lên Boss / cấp
        accent_color=(255, 130, 55),
    ),
    UpgradeSpec(
        id="buff_duration",
        name_key="upg_buff_duration",
        desc_key="upg_buff_duration_desc",
        max_level=5,
        costs=(65, 130, 220, 340, 500),
        per_level_value=0.10,       # +10% thời lượng Power-Up / cấp
        accent_color=(185, 110, 255),
    ),
    UpgradeSpec(
        id="coin_magnet",
        name_key="upg_coin_magnet",
        desc_key="upg_coin_magnet_desc",
        max_level=5,
        costs=(60, 120, 200, 320, 480),
        per_level_value=32.0,       # +32px lực hút xu thụ động / cấp
        accent_color=(255, 210, 65),
    ),
    UpgradeSpec(
        id="coin_bonus",
        name_key="upg_coin_bonus",
        desc_key="upg_coin_bonus_desc",
        max_level=5,
        costs=(75, 150, 260, 400, 600),
        per_level_value=0.10,       # +10% Xu cuối trận / cấp
        accent_color=(85, 235, 145),
    ),
)

UPGRADE_BY_ID: dict[str, UpgradeSpec] = {u.id: u for u in UPGRADE_CATALOG}


def get_upgrade_bonus_hearts(level: int) -> int:
    """Cấp 2 -> +1 Tim (tổng 4 Tim), Cấp 5 -> +2 Tim (tổng 5 Tim)."""
    if level >= 5:
        return 2
    if level >= 2:
        return 1
    return 0


# ==================== GÓI THƯƠNG MẠI (HYBRID CASUAL STORE PACKS) ====================

@dataclass(frozen=True)
class StorePackSpec:
    id: str
    name_key: str
    desc_key: str
    price_display: str
    reward_coins: int = 0
    reward_gems: int = 0
    unlock_skin_id: str | None = None
    removes_ads: bool = False
    one_time: bool = True
    accent_color: tuple[int, int, int] = (255, 205, 70)


STORE_PACKS: tuple[StorePackSpec, ...] = (
    StorePackSpec(
        id="starter_pack",
        name_key="pack_starter",
        desc_key="pack_starter_desc",
        price_display="$1.99",
        reward_coins=500,
        reward_gems=50,
        unlock_skin_id="ninja_cat",
        removes_ads=True,
        one_time=True,
        accent_color=(255, 115, 90),
    ),
    StorePackSpec(
        id="remove_ads",
        name_key="pack_remove_ads",
        desc_key="pack_remove_ads_desc",
        price_display="$2.99",
        reward_coins=200,
        reward_gems=30,
        removes_ads=True,
        one_time=True,
        accent_color=(85, 215, 255),
    ),
    StorePackSpec(
        id="thunder_bundle",
        name_key="pack_thunder",
        desc_key="pack_thunder_desc",
        price_display="$3.99",
        reward_coins=400,
        reward_gems=80,
        unlock_skin_id="thunder_wolf",
        one_time=True,
        accent_color=(255, 225, 65),
    ),
)

PACK_BY_ID: dict[str, StorePackSpec] = {p.id: p for p in STORE_PACKS}
