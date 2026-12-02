"""
Campaign Registry - Cấu hình Data-Driven cho Chế Độ Cốt Truyện Offline:
6 Chương × 3 Màn = 18 Màn chơi thiết kế thủ công + 6 Trận Đấu BOSS Phá Đảo!
Cốt truyện: "Hành Trình 6 Mảnh Lõi Thời Không (The 6 Chrono Shards)".
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BossSpec:
    id: str
    name_key: str
    title_key: str
    map_id: str
    max_hp: int
    accent_color: tuple[int, int, int]
    attack_interval: float
    enraged_interval: float
    pattern_kinds: tuple[str, ...]  # "low_wave" | "high_bolt" | "meteor_rain" | "laser_sweep" | "swoop"
    size: tuple[int, int] = (140, 140)


@dataclass(frozen=True)
class ChapterConfig:
    number: int
    map_id: str
    title_key: str
    subtitle_key: str
    boss_id: str
    accent_color: tuple[int, int, int]
    stage_ids: tuple[str, str, str]


@dataclass(frozen=True)
class StageConfig:
    id: str
    chapter: int
    stage_num: int
    map_id: str
    name_key: str
    objective_type: str             # "distance" | "collect_coins" | "fever_trigger" | "boss"
    target_value: int               # Khoảng cách (m), số xu, số lần fever, hoặc Boss HP
    boss_id: str | None
    seed: int
    speed_scale: float
    hazard_rate: float              # Tỷ lệ xuất hiện bẫy tương tác của map (0.0..0.55)
    star2_type: str                 # "coins" | "near_miss" | "skills_used" | "boss_fast"
    star2_target: int
    reward_coins: int
    reward_gems: int
    intro_dialogue: tuple[tuple[str, str], ...] = ()
    outro_dialogue: tuple[tuple[str, str], ...] = ()
    unlock_skin_id: str | None = None


BOSS_CATALOG: dict[str, BossSpec] = {
    "storm_roc": BossSpec(
        id="storm_roc",
        name_key="boss_storm_roc",
        title_key="boss_storm_roc_title",
        map_id="valley",
        max_hp=150,
        accent_color=(115, 225, 145),
        attack_interval=2.6,
        enraged_interval=1.9,
        pattern_kinds=("high_bolt", "low_wave", "swoop"),
    ),
    "pharaoh_scorp": BossSpec(
        id="pharaoh_scorp",
        name_key="boss_pharaoh_scorp",
        title_key="boss_pharaoh_scorp_title",
        map_id="desert",
        max_hp=200,
        accent_color=(248, 188, 72),
        attack_interval=2.45,
        enraged_interval=1.75,
        pattern_kinds=("low_wave", "high_bolt", "low_wave"),
    ),
    "magma_wyrm": BossSpec(
        id="magma_wyrm",
        name_key="boss_magma_wyrm",
        title_key="boss_magma_wyrm_title",
        map_id="volcano",
        max_hp=260,
        accent_color=(255, 102, 48),
        attack_interval=2.3,
        enraged_interval=1.65,
        pattern_kinds=("meteor_rain", "low_wave", "high_bolt"),
    ),
    "frost_titan": BossSpec(
        id="frost_titan",
        name_key="boss_frost_titan",
        title_key="boss_frost_titan_title",
        map_id="glacier",
        max_hp=320,
        accent_color=(115, 225, 255),
        attack_interval=2.2,
        enraged_interval=1.58,
        pattern_kinds=("meteor_rain", "low_wave", "laser_sweep"),
    ),
    "omega_99": BossSpec(
        id="omega_99",
        name_key="boss_omega_99",
        title_key="boss_omega_99_title",
        map_id="cyber",
        max_hp=400,
        accent_color=(195, 95, 255),
        attack_interval=2.05,
        enraged_interval=1.48,
        pattern_kinds=("laser_sweep", "high_bolt", "swoop"),
    ),
    "chrono_rex": BossSpec(
        id="chrono_rex",
        name_key="boss_chrono_rex",
        title_key="boss_chrono_rex_title",
        map_id="void_core",
        max_hp=520,
        accent_color=(255, 200, 70),
        attack_interval=1.9,
        enraged_interval=1.35,
        pattern_kinds=("laser_sweep", "meteor_rain", "low_wave", "swoop"),
        size=(156, 156),
    ),
}

CHAPTERS: tuple[ChapterConfig, ...] = (
    ChapterConfig(1, "valley", "ch1_title", "ch1_sub", "storm_roc", (95, 210, 125), ("1-1", "1-2", "1-3")),
    ChapterConfig(2, "desert", "ch2_title", "ch2_sub", "pharaoh_scorp", (245, 180, 70), ("2-1", "2-2", "2-3")),
    ChapterConfig(3, "volcano", "ch3_title", "ch3_sub", "magma_wyrm", (255, 95, 50), ("3-1", "3-2", "3-3")),
    ChapterConfig(4, "glacier", "ch4_title", "ch4_sub", "frost_titan", (105, 220, 255), ("4-1", "4-2", "4-3")),
    ChapterConfig(5, "cyber", "ch5_title", "ch5_sub", "omega_99", (190, 95, 255), ("5-1", "5-2", "5-3")),
    ChapterConfig(6, "void_core", "ch6_title", "ch6_sub", "chrono_rex", (255, 195, 75), ("6-1", "6-2", "6-3")),
)

STAGES: tuple[StageConfig, ...] = (
    # ==================== CHƯƠNG 1: THUNG LŨNG KHỞI NGUYÊN ====================
    StageConfig(
        id="1-1", chapter=1, stage_num=1, map_id="valley", name_key="st_1_1",
        objective_type="distance", target_value=650, boss_id=None, seed=1011, speed_scale=0.92, hazard_rate=0.28,
        star2_type="coins", star2_target=12, reward_coins=35, reward_gems=3,
        intro_dialogue=(
            ("speaker_guide", "dlg_1_1_a"),
            ("speaker_hero", "dlg_1_1_b"),
        ),
    ),
    StageConfig(
        id="1-2", chapter=1, stage_num=2, map_id="valley", name_key="st_1_2",
        objective_type="collect_coins", target_value=22, boss_id=None, seed=1012, speed_scale=0.98, hazard_rate=0.34,
        star2_type="skills_used", star2_target=1, reward_coins=45, reward_gems=4,
    ),
    StageConfig(
        id="1-3", chapter=1, stage_num=3, map_id="valley", name_key="st_1_3",
        objective_type="boss", target_value=150, boss_id="storm_roc", seed=1013, speed_scale=1.0, hazard_rate=0.22,
        star2_type="boss_fast", star2_target=55, reward_coins=120, reward_gems=15,
        intro_dialogue=(
            ("boss_storm_roc", "dlg_1_3_a"),
            ("speaker_hero", "dlg_1_3_b"),
        ),
        outro_dialogue=(
            ("speaker_guide", "dlg_1_3_win"),
        ),
    ),
    # ==================== CHƯƠNG 2: SA MẠC KIM TỰ THÁP ====================
    StageConfig(
        id="2-1", chapter=2, stage_num=1, map_id="desert", name_key="st_2_1",
        objective_type="distance", target_value=780, boss_id=None, seed=2021, speed_scale=1.0, hazard_rate=0.32,
        star2_type="coins", star2_target=16, reward_coins=55, reward_gems=4,
        intro_dialogue=(
            ("speaker_guide", "dlg_2_1_a"),
        ),
    ),
    StageConfig(
        id="2-2", chapter=2, stage_num=2, map_id="desert", name_key="st_2_2",
        objective_type="distance", target_value=950, boss_id=None, seed=2022, speed_scale=1.05, hazard_rate=0.38,
        star2_type="near_miss", star2_target=3, reward_coins=65, reward_gems=5,
    ),
    StageConfig(
        id="2-3", chapter=2, stage_num=3, map_id="desert", name_key="st_2_3",
        objective_type="boss", target_value=200, boss_id="pharaoh_scorp", seed=2023, speed_scale=1.04, hazard_rate=0.24,
        star2_type="boss_fast", star2_target=60, reward_coins=160, reward_gems=20,
        intro_dialogue=(
            ("boss_pharaoh_scorp", "dlg_2_3_a"),
        ),
        outro_dialogue=(
            ("speaker_guide", "dlg_2_3_win"),
        ),
    ),
    # ==================== CHƯƠNG 3: MIỆNG NÚI LỬA DUNG NHAM ====================
    StageConfig(
        id="3-1", chapter=3, stage_num=1, map_id="volcano", name_key="st_3_1",
        objective_type="distance", target_value=860, boss_id=None, seed=3031, speed_scale=1.04, hazard_rate=0.35,
        star2_type="coins", star2_target=18, reward_coins=75, reward_gems=5,
        intro_dialogue=(
            ("speaker_guide", "dlg_3_1_a"),
        ),
    ),
    StageConfig(
        id="3-2", chapter=3, stage_num=2, map_id="volcano", name_key="st_3_2",
        objective_type="distance", target_value=1080, boss_id=None, seed=3032, speed_scale=1.08, hazard_rate=0.40,
        star2_type="skills_used", star2_target=2, reward_coins=85, reward_gems=6,
    ),
    StageConfig(
        id="3-3", chapter=3, stage_num=3, map_id="volcano", name_key="st_3_3",
        objective_type="boss", target_value=260, boss_id="magma_wyrm", seed=3033, speed_scale=1.06, hazard_rate=0.25,
        star2_type="boss_fast", star2_target=65, reward_coins=220, reward_gems=25,
        intro_dialogue=(
            ("boss_magma_wyrm", "dlg_3_3_a"),
        ),
        outro_dialogue=(
            ("speaker_guide", "dlg_3_3_win"),
        ),
    ),
    # ==================== CHƯƠNG 4: BĂNG HÀ BẮC CỰC ====================
    StageConfig(
        id="4-1", chapter=4, stage_num=1, map_id="glacier", name_key="st_4_1",
        objective_type="distance", target_value=940, boss_id=None, seed=4041, speed_scale=1.06, hazard_rate=0.36,
        star2_type="coins", star2_target=20, reward_coins=95, reward_gems=6,
        intro_dialogue=(
            ("speaker_guide", "dlg_4_1_a"),
        ),
    ),
    StageConfig(
        id="4-2", chapter=4, stage_num=2, map_id="glacier", name_key="st_4_2",
        objective_type="fever_trigger", target_value=1, boss_id=None, seed=4042, speed_scale=1.10, hazard_rate=0.40,
        star2_type="near_miss", star2_target=4, reward_coins=110, reward_gems=8,
    ),
    StageConfig(
        id="4-3", chapter=4, stage_num=3, map_id="glacier", name_key="st_4_3",
        objective_type="boss", target_value=320, boss_id="frost_titan", seed=4043, speed_scale=1.08, hazard_rate=0.25,
        star2_type="boss_fast", star2_target=70, reward_coins=280, reward_gems=30,
        intro_dialogue=(
            ("boss_frost_titan", "dlg_4_3_a"),
        ),
        outro_dialogue=(
            ("speaker_guide", "dlg_4_3_win"),
        ),
    ),
    # ==================== CHƯƠNG 5: THÀNH PHỐ NEON 2099 ====================
    StageConfig(
        id="5-1", chapter=5, stage_num=1, map_id="cyber", name_key="st_5_1",
        objective_type="distance", target_value=1050, boss_id=None, seed=5051, speed_scale=1.10, hazard_rate=0.38,
        star2_type="coins", star2_target=24, reward_coins=120, reward_gems=8,
        intro_dialogue=(
            ("speaker_guide", "dlg_5_1_a"),
        ),
    ),
    StageConfig(
        id="5-2", chapter=5, stage_num=2, map_id="cyber", name_key="st_5_2",
        objective_type="distance", target_value=1250, boss_id=None, seed=5052, speed_scale=1.14, hazard_rate=0.44,
        star2_type="skills_used", star2_target=2, reward_coins=140, reward_gems=10,
    ),
    StageConfig(
        id="5-3", chapter=5, stage_num=3, map_id="cyber", name_key="st_5_3",
        objective_type="boss", target_value=400, boss_id="omega_99", seed=5053, speed_scale=1.12, hazard_rate=0.26,
        star2_type="boss_fast", star2_target=75, reward_coins=350, reward_gems=40,
        intro_dialogue=(
            ("boss_omega_99", "dlg_5_3_a"),
        ),
        outro_dialogue=(
            ("speaker_guide", "dlg_5_3_win"),
        ),
    ),
    # ==================== CHƯƠNG 6: LÕI THIÊN THẠCH HƯ KHÔNG (PHÁ ĐẢO!) ====================
    StageConfig(
        id="6-1", chapter=6, stage_num=1, map_id="void_core", name_key="st_6_1",
        objective_type="distance", target_value=1150, boss_id=None, seed=6061, speed_scale=1.14, hazard_rate=0.42,
        star2_type="near_miss", star2_target=4, reward_coins=160, reward_gems=12,
        intro_dialogue=(
            ("speaker_guide", "dlg_6_1_a"),
            ("boss_chrono_rex", "dlg_6_1_b"),
        ),
    ),
    StageConfig(
        id="6-2", chapter=6, stage_num=2, map_id="void_core", name_key="st_6_2",
        objective_type="distance", target_value=1400, boss_id=None, seed=6062, speed_scale=1.18, hazard_rate=0.46,
        star2_type="skills_used", star2_target=3, reward_coins=190, reward_gems=15,
    ),
    StageConfig(
        id="6-3", chapter=6, stage_num=3, map_id="void_core", name_key="st_6_3",
        objective_type="boss", target_value=520, boss_id="chrono_rex", seed=6063, speed_scale=1.15, hazard_rate=0.30,
        star2_type="boss_fast", star2_target=85, reward_coins=600, reward_gems=80,
        intro_dialogue=(
            ("boss_chrono_rex", "dlg_6_3_a"),
            ("speaker_hero", "dlg_6_3_b"),
        ),
        outro_dialogue=(
            ("boss_chrono_rex", "dlg_6_3_win_a"),
            ("speaker_guide", "dlg_6_3_win_b"),
        ),
        unlock_skin_id="cosmic_rex",
    ),
)

STAGE_BY_ID: dict[str, StageConfig] = {st.id: st for st in STAGES}
STAGE_ORDER: tuple[str, ...] = tuple(st.id for st in STAGES)


def get_stage(stage_id: str) -> StageConfig:
    return STAGE_BY_ID.get(stage_id, STAGES[0])


def get_next_stage_id(stage_id: str) -> str | None:
    try:
        idx = STAGE_ORDER.index(stage_id)
    except ValueError:
        return STAGE_ORDER[0]
    if idx + 1 < len(STAGE_ORDER):
        return STAGE_ORDER[idx + 1]
    return None


def get_boss_spec(boss_id: str) -> BossSpec:
    return BOSS_CATALOG.get(boss_id, BOSS_CATALOG["storm_roc"])


def get_stage_index(stage_id: str) -> int:
    try:
        return STAGE_ORDER.index(stage_id)
    except ValueError:
        return 0
