"""
Monetization Service - Kiến trúc thương mại hóa Hybrid Casual (F2P + Rewarded Ads + Store Packs).
Tách biệt hoàn toàn khỏi gameplay để chạy 100% offline/sandbox trên PC & Mobile Dev,
đồng thời sẵn sàng gắn SDK thật (AdMob / Unity Ads / CrazyGames / Poki / Google Play Billing).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from config.upgrades import PACK_BY_ID, StorePackSpec
from src.core.storage import get_profile

MonetizationBackend = Literal["offline_sandbox", "web_ads", "mobile_sdk"]


@dataclass(frozen=True)
class AdResult:
    rewarded: bool
    placement: str
    skipped_via_remove_ads: bool = False
    message_key: str = "ad_reward_granted"


@dataclass(frozen=True)
class PurchaseResult:
    success: bool
    pack_id: str
    message_key: str


class MonetizationService:
    """Adapter thương mại hóa có trách nhiệm cấp phát thưởng & lưu giao dịch vào Profile."""

    def __init__(self, backend: MonetizationBackend = "offline_sandbox") -> None:
        self.backend: MonetizationBackend = backend

    def has_removed_ads(self) -> bool:
        return get_profile().has_removed_ads()

    def is_pack_purchased(self, pack_id: str) -> bool:
        return get_profile().is_pack_purchased(pack_id)

    def show_rewarded_ad(self, placement: str) -> AdResult:
        """
        Hiển thị quảng cáo có thưởng (Rewarded Ad) theo placement:
        - 'boss_revive': Hồi sinh 1 lần giữa trận Boss với 2 Tim + 2s bất tử.
        - 'double_coins': Nhân đôi xu nhận được sau khi hoàn thành màn.
        - 'free_gems': Nhận +10 Kim Cương miễn phí ở màn Nhiệm Vụ.
        Nếu người chơi đã mua gói Gỡ Quảng Cáo -> nhận thưởng tức thì không cần xem QC!
        """
        if self.has_removed_ads():
            return AdResult(
                rewarded=True,
                placement=placement,
                skipped_via_remove_ads=True,
                message_key="ad_instant_vip",
            )
        # Ở chế độ offline_sandbox, mô phỏng hoàn tất xem quảng cáo để test đầy đủ luồng sản phẩm.
        return AdResult(
            rewarded=True,
            placement=placement,
            skipped_via_remove_ads=False,
            message_key="ad_reward_granted",
        )

    def purchase_pack(self, pack_id: str) -> PurchaseResult:
        """Mua gói thương mại (Starter Pack, Remove Ads, Thunder Bundle) trong offline sandbox."""
        spec: StorePackSpec | None = PACK_BY_ID.get(pack_id)
        if spec is None:
            return PurchaseResult(False, pack_id, "pack_invalid")
        profile = get_profile()
        if spec.one_time and profile.is_pack_purchased(pack_id):
            return PurchaseResult(False, pack_id, "pack_already_owned")

        profile.record_pack_purchase(
            pack_id=spec.id,
            reward_coins=spec.reward_coins,
            reward_gems=spec.reward_gems,
            unlock_skin_id=spec.unlock_skin_id,
            removes_ads=spec.removes_ads,
        )
        return PurchaseResult(True, pack_id, "pack_purchase_ok")


_monetization_service: MonetizationService | None = None


def get_monetization() -> MonetizationService:
    global _monetization_service
    if _monetization_service is None:
        _monetization_service = MonetizationService()
    return _monetization_service


def reset_monetization() -> None:
    global _monetization_service
    _monetization_service = None
