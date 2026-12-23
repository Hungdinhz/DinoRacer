"""
Campaign Registry (v2 — 60 Stages Edition) - Cấu hình Data-Driven cho Chế Độ Cốt Truyện Offline:
6 Chương × 10 Màn = 60 Màn chơi (tổng 180 Sao!) với 12 Kiểu Chơi (Archetypes) phân bổ thông minh,
Màn X-5 là Mini-Boss giữa chương, Màn X-9 là Cửa Tử, và Màn X-10 là Trùm Cuối Chương!
"""
from __future__ import annotations

from dataclasses import dataclass, field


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
class StageModifiers:
    """Biến thể luật chơi thực sự cho từng kiểu màn (Archetype)."""
    aerial_bias: float = 0.30          # Xác suất sinh quái bay (0.78 cho sky_raid)
    coin_rate_mult: float = 1.0        # Nhân mật độ chuỗi xu (2.2 cho coin_rush)
    powerup_bias: tuple[str, ...] = () # Ưu tiên vật phẩm đặc thù rơi nhiều hơn
    time_limit_sec: float = 0.0        # > 0 bật đồng hồ đếm ngược (time_rush)
    hp_override: int | None = None     # Ghi đè số Tim tối đa (vd 2 cho sudden_death)
    start_shield: bool = False         # Bắt đầu có sẵn Khiên bảo vệ
    start_swords: int = 0              # Số Kiếm mở màn cộng thêm
    start_skill_energy: float = 0.0    # Tỷ lệ % năng lượng Skill mở màn (0..100 -> quy đổi theo điểm Skill hero)
    fever_gain_mult: float = 1.0       # Hệ số tốc độ nạp thanh FEVER
    gap_mult: float = 1.0              # Giãn khoảng cách vật cản an toàn (cho turbo_run)
    night_mode: bool = False           # Hiệu ứng màn đêm có đèn pha chiếu sáng phía trước
    is_mini_boss: bool = False         # True cho Mini-Boss giữa chương (X-5)
    boss_hp_scale: float = 1.0         # 0.58 cho Mini-Boss X-5, 1.0 cho Boss X-10
    boss_single_phase: bool = False    # Mini-Boss 2 phase, Boss Cuối 3 phase!
    # Tham số thiết kế màn chơi DinoRacer 2D Action-Platformer (9-13 chunk dài & nhiều cao trào)
    course_chunks: int = 9             # Số phân đoạn chunk thiết kế thủ công trong màn
    has_secret_pipe: bool = True       # Có ống Warp Pipe dẫn vào phòng thưởng bí mật
    auto_scroll_speed: float = 0.0     # > 0 cho màn rượt đuổi auto-scroll (turbo_run)
    vertical_focus: bool = False       # Ưu tiên leo tháp, thang & bật tường (sky_raid)
    enemy_density: float = 1.0         # Hệ số mật độ quái tuần tra / bay / mai rùa


@dataclass(frozen=True)
class ChapterConfig:
    number: int
    map_id: str
    title_key: str
    subtitle_key: str
    boss_id: str
    accent_color: tuple[int, int, int]
    stage_ids: tuple[str, ...]


@dataclass(frozen=True)
class StageConfig:
    id: str
    chapter: int
    stage_num: int
    map_id: str
    archetype: str                  # 12 kiểu: sprint | coin_rush | sky_raid | slash_arena | mini_boss |
                                    #          time_rush | hazard_gauntlet | fever_storm | turbo_run |
                                    #          night_raid | sudden_death | chapter_boss
    name_key: str                   # Khóa tên ngắn theo archetype (ít chữ, nhìn hiểu ngay!)
    objective_type: str             # "score" | "collect_coins" | "dodge_aerial" | "destroy_obstacles" |
                                    # "dodge_obstacles" | "fever_trigger" | "mini_boss" | "boss"
    target_value: int
    boss_id: str | None
    seed: int
    speed_scale: float
    hazard_rate: float
    star2_type: str                 # "coins" | "near_miss" | "skills_used" | "boss_fast" | "time_left"
    star2_target: int
    reward_coins: int
    reward_gems: int
    modifiers: StageModifiers = field(default_factory=StageModifiers)
    intro_dialogue: tuple[tuple[str, str], ...] = ()
    outro_dialogue: tuple[tuple[str, str], ...] = ()
    unlock_skin_id: str | None = None


ARCHETYPE_COLORS: dict[str, tuple[int, int, int]] = {
    "sprint": (85, 215, 130),
    "coin_rush": (255, 208, 60),
    "sky_raid": (95, 200, 255),
    "slash_arena": (255, 135, 65),
    "mini_boss": (245, 108, 72),
    "time_rush": (120, 238, 210),
    "hazard_gauntlet": (235, 165, 58),
    "fever_storm": (248, 96, 196),
    "turbo_run": (85, 240, 255),
    "night_raid": (162, 128, 255),
    "sudden_death": (235, 72, 118),
    "chapter_boss": (248, 62, 82),
}


BOSS_CATALOG: dict[str, BossSpec] = {
    "storm_roc": BossSpec(
        id="storm_roc",
        name_key="boss_storm_roc",
        title_key="boss_storm_roc_title",
        map_id="valley",
        max_hp=320,
        accent_color=(115, 225, 145),
        attack_interval=2.10,
        enraged_interval=1.52,
        pattern_kinds=("fan_barrage", "swoop", "charge_dash", "low_wave", "summon_minions"),
    ),
    "pharaoh_scorp": BossSpec(
        id="pharaoh_scorp",
        name_key="boss_pharaoh_scorp",
        title_key="boss_pharaoh_scorp_title",
        map_id="desert",
        max_hp=420,
        accent_color=(248, 188, 72),
        attack_interval=1.98,
        enraged_interval=1.44,
        pattern_kinds=("ground_slam", "fan_barrage", "charge_dash", "high_bolt", "summon_minions"),
    ),
    "magma_wyrm": BossSpec(
        id="magma_wyrm",
        name_key="boss_magma_wyrm",
        title_key="boss_magma_wyrm_title",
        map_id="volcano",
        max_hp=540,
        accent_color=(255, 102, 48),
        attack_interval=1.88,
        enraged_interval=1.35,
        pattern_kinds=("meteor_rain", "ground_slam", "fan_barrage", "charge_dash", "summon_minions"),
    ),
    "frost_titan": BossSpec(
        id="frost_titan",
        name_key="boss_frost_titan",
        title_key="boss_frost_titan_title",
        map_id="glacier",
        max_hp=660,
        accent_color=(115, 225, 255),
        attack_interval=1.80,
        enraged_interval=1.28,
        pattern_kinds=("meteor_rain", "laser_sweep", "ground_slam", "fan_barrage", "summon_minions"),
    ),
    "omega_99": BossSpec(
        id="omega_99",
        name_key="boss_omega_99",
        title_key="boss_omega_99_title",
        map_id="cyber",
        max_hp=820,
        accent_color=(195, 95, 255),
        attack_interval=1.70,
        enraged_interval=1.22,
        pattern_kinds=("cross_laser", "fan_barrage", "charge_dash", "laser_sweep", "summon_minions"),
    ),
    "chrono_rex": BossSpec(
        id="chrono_rex",
        name_key="boss_chrono_rex",
        title_key="boss_chrono_rex_title",
        map_id="void_core",
        max_hp=1050,
        accent_color=(255, 200, 70),
        attack_interval=1.60,
        enraged_interval=1.12,
        pattern_kinds=("cross_laser", "meteor_rain", "charge_dash", "ground_slam", "fan_barrage", "summon_minions"),
        size=(156, 156),
    ),
}

STAGES_PER_CHAPTER = 10
CAMPAIGN_SCHEMA_VERSION = 2

CHAPTERS: tuple[ChapterConfig, ...] = (
    ChapterConfig(1, "valley", "ch1_title", "ch1_sub", "storm_roc", (95, 210, 125), tuple(f"1-{i}" for i in range(1, 11))),
    ChapterConfig(2, "desert", "ch2_title", "ch2_sub", "pharaoh_scorp", (245, 180, 70), tuple(f"2-{i}" for i in range(1, 11))),
    ChapterConfig(3, "volcano", "ch3_title", "ch3_sub", "magma_wyrm", (255, 95, 50), tuple(f"3-{i}" for i in range(1, 11))),
    ChapterConfig(4, "glacier", "ch4_title", "ch4_sub", "frost_titan", (105, 220, 255), tuple(f"4-{i}" for i in range(1, 11))),
    ChapterConfig(5, "cyber", "ch5_title", "ch5_sub", "omega_99", (190, 95, 255), tuple(f"5-{i}" for i in range(1, 11))),
    ChapterConfig(6, "void_core", "ch6_title", "ch6_sub", "chrono_rex", (255, 195, 75), tuple(f"6-{i}" for i in range(1, 11))),
)

# Phân bổ 12 kiểu chơi (10 kiểu DUY NHẤT mỗi chương — KHÔNG lặp lại trong cùng 1 chương!)
_CHAPTER_ARCHETYPES: dict[int, tuple[str, ...]] = {
    1: ("sprint", "coin_rush", "sky_raid", "slash_arena", "mini_boss", "time_rush", "hazard_gauntlet", "fever_storm", "sudden_death", "chapter_boss"),
    2: ("sprint", "hazard_gauntlet", "coin_rush", "night_raid", "mini_boss", "sky_raid", "slash_arena", "time_rush", "sudden_death", "chapter_boss"),
    3: ("sprint", "slash_arena", "hazard_gauntlet", "sky_raid", "mini_boss", "turbo_run", "fever_storm", "coin_rush", "sudden_death", "chapter_boss"),
    4: ("sprint", "turbo_run", "coin_rush", "hazard_gauntlet", "mini_boss", "night_raid", "time_rush", "fever_storm", "sudden_death", "chapter_boss"),
    5: ("sprint", "sky_raid", "slash_arena", "night_raid", "mini_boss", "hazard_gauntlet", "turbo_run", "time_rush", "sudden_death", "chapter_boss"),
    6: ("sprint", "fever_storm", "night_raid", "slash_arena", "mini_boss", "turbo_run", "hazard_gauntlet", "sky_raid", "sudden_death", "chapter_boss"),
}

# Lời thoại siêu ngắn chỉ đặt ở 3 mốc quan trọng mỗi chương (X-1, X-5, X-10)
_STAGE_DIALOGUES: dict[str, tuple[tuple[tuple[str, str], ...], tuple[tuple[str, str], ...]]] = {
    "1-1": ((("speaker_guide", "dlg_1_1_a"),), ()),
    "1-5": ((("boss_storm_roc", "dlg_mini_1"),), ()),
    "1-10": ((("boss_storm_roc", "dlg_1_3_a"),), (("speaker_guide", "dlg_1_3_win"),)),
    "2-1": ((("speaker_guide", "dlg_2_1_a"),), ()),
    "2-5": ((("boss_pharaoh_scorp", "dlg_mini_2"),), ()),
    "2-10": ((("boss_pharaoh_scorp", "dlg_2_3_a"),), (("speaker_guide", "dlg_2_3_win"),)),
    "3-1": ((("speaker_guide", "dlg_3_1_a"),), ()),
    "3-5": ((("boss_magma_wyrm", "dlg_mini_3"),), ()),
    "3-10": ((("boss_magma_wyrm", "dlg_3_3_a"),), (("speaker_guide", "dlg_3_3_win"),)),
    "4-1": ((("speaker_guide", "dlg_4_1_a"),), ()),
    "4-5": ((("boss_frost_titan", "dlg_mini_4"),), ()),
    "4-10": ((("boss_frost_titan", "dlg_4_3_a"),), (("speaker_guide", "dlg_4_3_win"),)),
    "5-1": ((("speaker_guide", "dlg_5_1_a"),), ()),
    "5-5": ((("boss_omega_99", "dlg_mini_5"),), ()),
    "5-10": ((("boss_omega_99", "dlg_5_3_a"),), (("speaker_guide", "dlg_5_3_win"),)),
    "6-1": ((("speaker_guide", "dlg_6_1_a"),), ()),
    "6-5": ((("boss_chrono_rex", "dlg_mini_6"),), ()),
    "6-10": ((("boss_chrono_rex", "dlg_6_3_a"),), (("speaker_guide", "dlg_6_3_win_b"),)),
}


def _build_all_stages() -> tuple[StageConfig, ...]:
    stages: list[StageConfig] = []
    for ch in CHAPTERS:
        c = ch.number
        c_idx = c - 1  # 0..5
        bspec = BOSS_CATALOG[ch.boss_id]
        base_speed = 0.85 + c_idx * 0.036  # 0.85 -> 1.03 mượt mà không sốc tốc độ
        archetypes = _CHAPTER_ARCHETYPES[c]

        for s_num, arch in enumerate(archetypes, start=1):
            sid = f"{c}-{s_num}"
            seed = c * 10000 + s_num * 137 + 71
            intro, outro = _STAGE_DIALOGUES.get(sid, ((), ()))
            spd = round(base_speed + (s_num - 1) * 0.008, 3)
            base_coins = 35 + c_idx * 18 + s_num * 6
            base_gems = 2 + (c_idx // 2) + (1 if s_num >= 6 else 0)

            boss_id: str | None = None
            unlock_skin: str | None = None
            haz_rate = 0.28 + c_idx * 0.02
            mods = StageModifiers()

            if arch == "sprint":
                obj_type = "score"
                target = 220 + c_idx * 90
                star2_type, star2_target = "coins", 16 + c_idx * 4
                mods = StageModifiers(
                    course_chunks=9 + (c_idx // 2),
                    has_secret_pipe=True,
                    enemy_density=1.0 + c_idx * 0.08,
                )
            elif arch == "coin_rush":
                obj_type = "collect_coins"
                target = 30 + c_idx * 10
                star2_type, star2_target = "skills_used", 1 + (c_idx // 3)
                mods = StageModifiers(
                    coin_rate_mult=2.3,
                    powerup_bias=("magnet", "x2", "double_jump"),
                    course_chunks=9 + (c_idx // 2),
                    has_secret_pipe=True,
                    enemy_density=0.95,
                )
            elif arch == "sky_raid":
                obj_type = "dodge_aerial"
                target = 10 + c_idx * 3
                star2_type, star2_target = "near_miss", 2 + (c_idx // 2)
                haz_rate = 0.14
                mods = StageModifiers(
                    aerial_bias=0.78,
                    powerup_bias=("shield", "slowmo"),
                    course_chunks=9 + (c_idx // 2),
                    has_secret_pipe=True,
                    vertical_focus=True,
                    enemy_density=1.15,
                )
            elif arch == "slash_arena":
                obj_type = "destroy_obstacles"
                target = 12 + c_idx * 4
                star2_type, star2_target = "skills_used", 1 + (c_idx // 3)
                haz_rate = 0.16
                mods = StageModifiers(
                    powerup_bias=("sword", "energy_orb", "sword"),
                    start_swords=3,
                    start_skill_energy=40.0,
                    course_chunks=9 + (c_idx // 2),
                    has_secret_pipe=True,
                    enemy_density=1.5,
                )
            elif arch == "mini_boss":
                obj_type = "mini_boss"
                boss_id = ch.boss_id
                mini_hp = max(160, int(round(bspec.max_hp * 0.58)))
                target = mini_hp
                star2_type, star2_target = "boss_fast", 58 + c_idx * 7
                base_coins = 95 + c_idx * 40
                base_gems = 9 + c_idx * 3
                haz_rate = 0.14
                mods = StageModifiers(
                    is_mini_boss=True,
                    boss_hp_scale=0.58,
                    boss_single_phase=False,
                    start_swords=2,
                    start_skill_energy=30.0,
                    course_chunks=1,
                    has_secret_pipe=False,
                    enemy_density=0.0,
                )
            elif arch == "time_rush":
                obj_type = "score"
                target = 240 + c_idx * 85
                t_lim = float(98 + c_idx * 8)  # 98s -> 138s cho hành trình dài 10-12 chunk
                star2_type, star2_target = "time_left", 16
                spd = round(spd * 1.05, 3)
                mods = StageModifiers(
                    time_limit_sec=t_lim,
                    powerup_bias=("x2", "speed", "energy_orb"),
                    course_chunks=10 + (c_idx // 2),
                    has_secret_pipe=False,
                    enemy_density=1.05,
                )
            elif arch == "hazard_gauntlet":
                obj_type = "dodge_obstacles"
                target = 16 + c_idx * 4
                star2_type, star2_target = "coins", 16 + c_idx * 4
                haz_rate = 0.62
                mods = StageModifiers(
                    powerup_bias=("shield", "double_jump", "slowmo"),
                    course_chunks=10 + (c_idx // 2),
                    has_secret_pipe=True,
                    enemy_density=1.2,
                )
            elif arch == "fever_storm":
                obj_type = "fever_trigger"
                target = 1 if c <= 3 else 2
                star2_type, star2_target = "near_miss", 3 + (c_idx // 2)
                mods = StageModifiers(
                    fever_gain_mult=1.70,
                    powerup_bias=("fever_star", "magnet", "fever_star"),
                    course_chunks=10 + (c_idx // 2),
                    has_secret_pipe=True,
                    enemy_density=1.45,
                )
            elif arch == "turbo_run":
                obj_type = "score"
                target = 260 + c_idx * 90
                star2_type, star2_target = "near_miss", 2 + (c_idx // 2)
                spd = round(spd * 1.16, 3)
                haz_rate = 0.20
                mods = StageModifiers(
                    gap_mult=1.24,
                    powerup_bias=("shield", "slowmo", "x2"),
                    course_chunks=10 + (c_idx // 3),
                    has_secret_pipe=False,
                    auto_scroll_speed=155.0 + c_idx * 14.0,
                    enemy_density=1.15,
                )
            elif arch == "night_raid":
                obj_type = "score"
                target = 240 + c_idx * 85
                star2_type, star2_target = "coins", 16 + c_idx * 4
                haz_rate = 0.24
                mods = StageModifiers(
                    night_mode=True,
                    powerup_bias=("shield", "magnet", "energy_orb"),
                    course_chunks=10 + (c_idx // 2),
                    has_secret_pipe=True,
                    enemy_density=1.2,
                )
            elif arch == "sudden_death":
                obj_type = "score"
                target = 250 + c_idx * 90
                star2_type, star2_target = "skills_used", 1 + (c_idx // 3)
                base_coins = int(round(base_coins * 1.85))
                base_gems = 7 + c_idx * 2
                mods = StageModifiers(
                    hp_override=2 if c <= 4 else 1,
                    start_shield=True,
                    start_swords=1,
                    powerup_bias=("shield", "sword", "slowmo"),
                    course_chunks=10 + (c_idx // 2),
                    has_secret_pipe=True,
                    enemy_density=1.3,
                )
            else:  # chapter_boss (Màn X-10!)
                obj_type = "boss"
                boss_id = ch.boss_id
                target = bspec.max_hp
                star2_type, star2_target = "boss_fast", 95 + c_idx * 10
                base_coins = 180 + c_idx * 95
                base_gems = 20 + c_idx * 12
                haz_rate = 0.18
                if sid == "6-10":
                    unlock_skin = "cosmic_rex"
                mods = StageModifiers(
                    start_swords=2,
                    start_skill_energy=25.0,
                    course_chunks=1,
                    has_secret_pipe=False,
                    enemy_density=0.0,
                )

            stages.append(
                StageConfig(
                    id=sid,
                    chapter=c,
                    stage_num=s_num,
                    map_id=ch.map_id,
                    archetype=arch,
                    name_key=f"arch_{arch}",
                    objective_type=obj_type,
                    target_value=target,
                    boss_id=boss_id,
                    seed=seed,
                    speed_scale=spd,
                    hazard_rate=min(0.68, haz_rate),
                    star2_type=star2_type,
                    star2_target=star2_target,
                    reward_coins=base_coins,
                    reward_gems=base_gems,
                    modifiers=mods,
                    intro_dialogue=intro,
                    outro_dialogue=outro,
                    unlock_skin_id=unlock_skin,
                )
            )
    return tuple(stages)


STAGES: tuple[StageConfig, ...] = _build_all_stages()
STAGE_BY_ID: dict[str, StageConfig] = {st.id: st for st in STAGES}
STAGE_ORDER: tuple[str, ...] = tuple(st.id for st in STAGES)
FINAL_STAGE_ID: str = STAGE_ORDER[-1]  # "6-10"
BOSS_STAGE_IDS: tuple[str, ...] = tuple(f"{c}-{STAGES_PER_CHAPTER}" for c in range(1, len(CHAPTERS) + 1))
TOTAL_CAMPAIGN_STARS: int = len(STAGES) * 3  # 180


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
