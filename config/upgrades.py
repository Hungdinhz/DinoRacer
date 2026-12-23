"""
Permanent Workshop Upgrades (Xưởng Nâng Cấp v3.0 — 3 Nhánh × 4 Mục = 12 Nâng Cấp + Mốc Đặc Quyền Lv.5):
- Nhánh Chiến Đấu (combat): boss_damage, sword_mastery, stomp_shockwave, skill_charge
- Nhánh Sinh Tồn & Cơ Động (survival): max_hp, armor_iframes, dash_agility, buff_duration
- Nhánh Kho Báu & Di Vật (economy): coin_magnet, coin_bonus, fever_mastery, relic_fortune
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UpgradeSpec:
    id: str
    category: str             # "combat" | "survival" | "economy"
    name_key: str             # Fallback title text / i18n key
    display_name: str
    desc_short: str
    perk_lv5: str             # Mốc đặc quyền mở khóa khi đạt Lv.5!
    max_level: int
    costs_coins: tuple[int, ...]
    accent_color: tuple[int, int, int]
    stat_unit: str
    per_level_value: float
    base_value: float = 0.0
    power_per_lv: int = 25

    @property
    def costs(self) -> tuple[int, ...]:
        return self.costs_coins


UPGRADE_TABS: tuple[tuple[str, str, tuple[int, int, int]], ...] = (
    ("combat", "CHIẾN ĐẤU", (255, 118, 86)),
    ("survival", "SINH TỒN & CƠ ĐỘNG", (88, 224, 178)),
    ("economy", "KHO BÁU & DI VẬT", (255, 206, 68)),
)

UPGRADE_CATALOG: tuple[UpgradeSpec, ...] = (
    # ==================== CHIẾN ĐẤU (COMBAT) ====================
    UpgradeSpec(
        id="boss_damage",
        category="combat",
        name_key="upg_boss_damage",
        display_name="Sát Thương Boss",
        desc_short="Tăng sát thương Kiếm, Phản Đòn, Lõi & Kỹ năng lên Boss.",
        perk_lv5="Lv.5: +25% Sát thương chí mạng khi Dẫm Đầu Boss!",
        max_level=5,
        costs_coins=(90, 200, 380, 650, 1050),
        accent_color=(255, 96, 108),
        stat_unit="%",
        per_level_value=15.0,
        base_value=100.0,
        power_per_lv=32,
    ),
    UpgradeSpec(
        id="sword_mastery",
        category="combat",
        name_key="upg_sword_mastery",
        display_name="Kiếm Thuật Cổ Đại",
        desc_short="Tăng tầm chém Kiếm & tự nạp +1 Kiếm theo mốc điểm đạt được.",
        perk_lv5="Lv.5: Chém phóng sóng kiếm tầm xa xuyên qua cả Kỵ Sĩ Khiên!",
        max_level=5,
        costs_coins=(85, 190, 350, 600, 980),
        accent_color=(255, 162, 68),
        stat_unit="px tầm",
        per_level_value=24.0,
        base_value=0.0,
        power_per_lv=30,
    ),
    UpgradeSpec(
        id="stomp_shockwave",
        category="combat",
        name_key="upg_stomp_shockwave",
        display_name="Sóng Chấn Dẫm Đầu",
        desc_short="Dẫm 1 quái tạo xung kích hất gục luôn các quái ở gần.",
        perk_lv5="Lv.5: Nhân đôi thưởng điểm từ chuỗi Dẫm Đầu liên tiếp!",
        max_level=5,
        costs_coins=(80, 175, 320, 560, 920),
        accent_color=(255, 198, 68),
        stat_unit="px rộng",
        per_level_value=16.0,
        base_value=36.0,
        power_per_lv=28,
    ),
    UpgradeSpec(
        id="skill_charge",
        category="combat",
        name_key="upg_skill_charge",
        display_name="Hội Tụ Kỹ Năng",
        desc_short="Tăng tốc độ tích điểm cho Kỹ Năng Chủ Động (Q).",
        perk_lv5="Lv.5: Mở đầu mọi màn chơi với sẵn 20% điểm Kỹ Năng!",
        max_level=5,
        costs_coins=(85, 195, 360, 620, 1000),
        accent_color=(85, 228, 255),
        stat_unit="% tốc",
        per_level_value=8.0,
        base_value=100.0,
        power_per_lv=30,
    ),
    # ==================== SINH TỒN & CƠ ĐỘNG (SURVIVAL) ====================
    UpgradeSpec(
        id="max_hp",
        category="survival",
        name_key="upg_max_hp",
        display_name="Trái Tim Khủng Long",
        desc_short="Tăng giới hạn số Tim HP tối đa trong Cốt Truyện & Boss.",
        perk_lv5="Lv.5: Tự hồi +1 Tim mỗi khi kích hoạt Cờ Checkpoint!",
        max_level=5,
        costs_coins=(100, 220, 420, 720, 1150),
        accent_color=(248, 72, 102),
        stat_unit=" Tim",
        per_level_value=1.0,
        base_value=3.0,
        power_per_lv=35,
    ),
    UpgradeSpec(
        id="armor_iframes",
        category="survival",
        name_key="upg_armor_iframes",
        display_name="Vảy Giáp Cổ Đại",
        desc_short="Kéo dài thời gian bất tử an toàn sau mỗi lần trúng đòn.",
        perk_lv5="Lv.5: Tự trang bị sẵn Khiên Năng Lượng khi bắt đầu màn!",
        max_level=5,
        costs_coins=(75, 170, 310, 540, 880),
        accent_color=(92, 198, 255),
        stat_unit="s bất tử",
        per_level_value=0.25,
        base_value=1.35,
        power_per_lv=26,
    ),
    UpgradeSpec(
        id="dash_agility",
        category="survival",
        name_key="upg_dash_agility",
        display_name="Bước Lướt Gió",
        desc_short="Giảm hồi chiêu Lướt Gió [Shift] và tăng tốc chạy linh hoạt.",
        perk_lv5="Lv.5: Lướt Gió xuyên qua đạn thường không mất máu!",
        max_level=5,
        costs_coins=(85, 185, 340, 590, 960),
        accent_color=(88, 245, 182),
        stat_unit="s hồi",
        per_level_value=-0.17,
        base_value=1.85,
        power_per_lv=30,
    ),
    UpgradeSpec(
        id="buff_duration",
        category="survival",
        name_key="upg_buff_duration",
        display_name="Bền Bỉ Vật Phẩm",
        desc_short="Kéo dài thời lượng mọi Power-Up (Khiên, Nam châm, x2, Nhảy kép).",
        perk_lv5="Lv.5: Giữ nguyên chuỗi Combo lần đầu tiên bị trúng đòn!",
        max_level=5,
        costs_coins=(70, 160, 300, 520, 840),
        accent_color=(188, 118, 255),
        stat_unit="% dài",
        per_level_value=12.0,
        base_value=100.0,
        power_per_lv=24,
    ),
    # ==================== KHO BÁU & DI VẬT (ECONOMY) ====================
    UpgradeSpec(
        id="coin_magnet",
        category="economy",
        name_key="upg_coin_magnet",
        display_name="Từ Trường Hổ Phách",
        desc_short="Mở rộng bán kính tự động hút Xu xung quanh nhân vật.",
        perk_lv5="Lv.5: Tự động hút cả các vật phẩm Power-Up gần bạn!",
        max_level=5,
        costs_coins=(65, 150, 280, 480, 780),
        accent_color=(255, 132, 76),
        stat_unit="px hút",
        per_level_value=35.0,
        base_value=54.0,
        power_per_lv=24,
    ),
    UpgradeSpec(
        id="coin_bonus",
        category="economy",
        name_key="upg_coin_bonus",
        display_name="Kho Báu Cổ Đại",
        desc_short="Tăng tổng số Xu thưởng nhận được sau mỗi màn chơi.",
        perk_lv5="Lv.5: 15% cơ hội mỗi Xu nhặt được hóa thành Xu Vàng x3!",
        max_level=5,
        costs_coins=(75, 175, 330, 580, 940),
        accent_color=(255, 212, 56),
        stat_unit="% Xu",
        per_level_value=12.0,
        base_value=100.0,
        power_per_lv=26,
    ),
    UpgradeSpec(
        id="fever_mastery",
        category="economy",
        name_key="upg_fever_mastery",
        display_name="Lõi Nhiệt FEVER",
        desc_short="Kéo dài thời gian FEVER và giảm nhẹ điểm cần nạp (-12/cấp).",
        perk_lv5="Lv.5: Khi bật FEVER, chạm đạn Boss chuyển hóa thành Xu!",
        max_level=5,
        costs_coins=(90, 200, 370, 640, 1020),
        accent_color=(255, 92, 198),
        stat_unit="s FEVER",
        per_level_value=0.6,
        base_value=6.0,
        power_per_lv=32,
    ),
    UpgradeSpec(
        id="relic_fortune",
        category="economy",
        name_key="upg_relic_fortune",
        display_name="Khai Quật Hổ Phách",
        desc_short="Giảm chi phí Gem hồi sinh & tăng may mắn từ Khối Hổ Phách.",
        perk_lv5="Lv.5: Tặng 1 lần Hồi Sinh MIỄN PHÍ trong mỗi trận Boss!",
        max_level=5,
        costs_coins=(85, 190, 350, 610, 990),
        accent_color=(248, 168, 42),
        stat_unit=" Gem hồi",
        per_level_value=-0.6,
        base_value=5.0,
        power_per_lv=28,
    ),
)

UPGRADE_BY_ID: dict[str, UpgradeSpec] = {u.id: u for u in UPGRADE_CATALOG}


def get_upgrades_by_category(category: str) -> list[UpgradeSpec]:
    return [u for u in UPGRADE_CATALOG if u.category == category]


def get_upgrade_cost(upgrade_id: str, current_level: int) -> int | None:
    spec = UPGRADE_BY_ID.get(upgrade_id)
    if spec is None or current_level >= spec.max_level:
        return None
    idx = max(0, min(len(spec.costs_coins) - 1, int(current_level)))
    return spec.costs_coins[idx]


def format_upgrade_stat(spec: UpgradeSpec, level: int) -> str:
    val = spec.base_value + spec.per_level_value * level
    if spec.id == "relic_fortune":
        return f"{max(2, 5 - level)} Gem"
    if abs(val - round(val)) < 0.01:
        return f"{int(round(val))}{spec.stat_unit}"
    return f"{val:.2f}{spec.stat_unit}"


def compute_total_power(profile) -> tuple[int, int, int]:
    """Tính (Tổng Lực Chiến, Tổng cấp đã nâng, Tổng cấp tối đa)."""
    power = 100
    cur_lvs = 0
    max_lvs = 0
    for spec in UPGRADE_CATALOG:
        lv = profile.get_upgrade_level(spec.id)
        cur_lvs += lv
        max_lvs += spec.max_level
        power += lv * spec.power_per_lv + (60 if lv >= spec.max_level else 0)
    return power, cur_lvs, max_lvs


def get_upgrade_bonus_hearts(level: int) -> int:
    """Mỗi cấp max_hp cộng thêm +1 Tim (tối đa +5 Tim -> 8 Tim)."""
    return max(0, min(5, int(level)))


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
