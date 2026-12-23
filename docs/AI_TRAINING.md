# Hướng Dẫn Huấn Luyện AI (PPO / Gymnasium / ONNX) — DinoRacer Ultimate

## 1. Kiến trúc & Lý do thiết kế
- **Không dùng IPC/subprocess hay port lại vật lý**: Lõi mô phỏng `src/sim/WorldSim` đã được viết 100% bằng Python thuần, bước cố định 60Hz (`SIM_DT = 1/60`), RNG có seed, không phụ thuộc Pygame/DOM. Vì vậy `src/ai/platformer_env.py` (`DinoPlatformerEnv`) bọc trực tiếp `WorldSim` ngay trong tiến trình -> đạt tốc độ mô phỏng hàng nghìn bước/giây, không tốn chi phí tuần tự hóa, và **luật va chạm giữa AI / Client / Server khớp nhau 100%**.
- **Chống gian lận (Fairness)**: Bot AI chỉ đọc vector quan sát 36 chiều nằm trong tầm nhìn người chơi (`[-320px, +560px] × [-260px, +260px]`). Trong phòng Online (`server/game_room.py`), Bot chạy **ngay trên Server** nên người chơi không thể can thiệp.

## 2. Cài đặt thư viện huấn luyện
```powershell
pip install -r requirements-ai.txt
```
Bao gồm: `gymnasium`, `stable-baselines3`, `torch`, `onnx`, `onnxruntime`, `tensorboard`, `numpy`.

> Lưu ý: Nếu chưa cài các gói trên hoặc chưa có file `.onnx`, game và server vẫn chạy bình thường nhờ bộ suy luận dự phòng công bằng `RuleBasedPlatformerBot` (đọc đúng cùng vector 36 chiều!).

## 3. Không gian Quan sát (36 chiều, chuẩn hóa `[-1, 1]`), Hành động & Thưởng

### Observation (`Box(-1, 1, (36,))`)
- **Bản thân (10)**: `vx, vy, facing, on_ground, is_ducking, is_big, is_fever, hp_ratio, has_shield, skill_ready`
- **Địa hình & khoảng hở (12)**: `ceil_clearance, pit_dist, pit_width, wall_dist, wall_height, low_tunnel, ladder_dx, ladder_dy, block_dx, block_dy, block_kind, ground_delta`
- **Quái & đạn gần nhất (6)**: `enemy_dx, enemy_dy, enemy_stompable, enemy_vx, proj_dx, proj_dy`
- **Xu / Power-up / Đích (4)**: `item_dx, item_dy, is_powerup, goal_dx`
- **Đối thủ / Boss gần nhất (4)**: `opp_dx, opp_dy, opp_hp_ratio, opp_vulnerable`

### Action (`MultiDiscrete([3, 3, 2, 2])`)
- `move_x`: `0=Trái`, `1=Đứng yên`, `2=Phải`
- `vert`: `0=Không`, `1=Nhảy`, `2=Cúi/Xuống`
- `sword`: `0=Không`, `1=Chém kiếm`
- `skill`: `0=Không`, `1=Kích hoạt Kỹ năng`

### Reward (`RewardConfig` trong `src/ai/platformer_env.py`)
| Thành phần | Hệ số mặc định | Mục đích |
| :--- | :---: | :--- |
| `progress_per_px` | `+0.015` | Khuyến khích tiến về phía đích |
| `coin_reward` | `+1.5` | Khuyến khích nhặt Xu |
| `star_coin_reward` | `+5.0` | Thưởng lớn khi lấy Star Coin |
| `block_bump_reward` | `+2.0` | Khuyến khích húc khối `?`/gạch |
| `enemy_kill_reward` | `+3.0` | Khuyến khích dẫm/hạ quái |
| `boss_damage_reward` | `+0.15` | Thưởng theo mỗi HP Boss |
| `goal_clear_reward` | `+25.0` | Thưởng về Cột Cờ Đích |
| `pvp_win_reward` | `+30.0` | Thưởng thắng PvP |
| `pvp_lose_penalty` | `-20.0` | Phạt thua PvP |
| `damage_penalty` | `-6.0` | Phạt khi mất máu |
| `death_penalty` | `-20.0` | Phạt khi chết |
| `stall_penalty` | `-0.02` | Phạt nếu đứng im > 1.5s |
| `oscillation_penalty` | `-0.05` | Phạt lặp trái-phải vô ích |

## 4. Lệnh huấn luyện Curriculum 3 giai đoạn & Self-Play Pool
```powershell
# Giai đoạn 0: Cơ bản (chạy, nhặt xu, cụng khối ?, bậc thấp)
python tools/train_ppo.py --stage 0 --timesteps 200000 --n-envs 4 --seed 42

# Giai đoạn 1: Địa hình đầy đủ (hố vực, hầm cúi 1 ô + lối trên, quái, domain randomization)
python tools/train_ppo.py --stage 1 --timesteps 500000 --n-envs 4 --seed 43 --resume models_ppo/stage0_final.zip

# Giai đoạn 2: PvP Self-Play với pool checkpoint cũ (tránh học vòng tròn!)
python tools/train_ppo.py --stage 2 --timesteps 800000 --n-envs 4 --seed 44 --resume models_ppo/stage1_final.zip --selfplay-pool models_ppo/pool
```

## 5. Theo dõi huấn luyện bằng TensorBoard
```powershell
tensorboard --logdir runs/dino_ppo
```
Sau đó mở trình duyệt tại `http://localhost:6006`.

## 6. Đánh giá tự động trên tập Seed tách biệt (chưa từng gặp khi train)
```powershell
# Đánh giá fallback Bot (chạy được ngay không cần cài torch/SB3)
python tools/eval_ai.py --policy fallback --difficulty normal --stage 1 --episodes 10 --seed-offset 100000

# Đánh giá checkpoint PPO
python tools/eval_ai.py --policy ppo --model models_ppo/stage2_final.zip --stage 2 --episodes 20 --seed-offset 100000

# Đánh giá model ONNX thực tế
python tools/eval_ai.py --policy onnx --model assets/models/bot_hard.onnx --stage 2 --episodes 20 --seed-offset 100000
```

## 7. Xuất model sang ONNX & Đưa vào Game (3 mức độ khó)
```powershell
python tools/export_onnx.py --checkpoint models_ppo/stage0_final.zip --out assets/models/bot_easy.onnx
python tools/export_onnx.py --checkpoint models_ppo/stage1_final.zip --out assets/models/bot_normal.onnx
python tools/export_onnx.py --checkpoint models_ppo/stage2_final.zip --out assets/models/bot_hard.onnx
```
`BotAgent` sẽ tự động phát hiện và nạp:
- `assets/models/bot_easy.onnx` (kèm độ trễ phản xạ `140ms`, nhiễu hành động `12%`)
- `assets/models/bot_normal.onnx` (độ trễ `60ms`, nhiễu `4%`)
- `assets/models/bot_hard.onnx` (độ trễ `0ms`, nhiễu `0%`)

Để thay model mới trong game/server: chỉ cần ghi đè file `.onnx` tương ứng trong `assets/models/` và khởi động lại game hoặc server!


## 8. Xem AI Chơi & Huấn Luyện Trực Tiếp Ngay Trong Game (Visual AI Lab)

Từ bản **v3.0**, bạn **không cần chỉ nhìn các con số khô khan trong terminal** nữa! Mở game (`python main.py`) và chọn **PHÒNG THÍ NGHIỆM AI (AI LAB)** để sử dụng 3 chế độ trực quan bằng hình ảnh pixel-art thật:

1. **XEM AI CHƠI TRỰC TIẾP (Live AI Spectator)**:
   - Tự động nhận diện mọi checkpoint `.zip` trong `models_ppo/` (vd: `stage0_final.zip`) và `.onnx` trong `assets/models/`.
   - Chọn bản đồ muốn xem (6 Biome thật hoặc Map Train).
   - Hiển thị trực tiếp **Tia Cảm Biến 36 Chiều** (tới hố vực, tường, khối Hổ Phách, quái, đồng xu) + **Tay Cầm Ảo Sáng Đèn** (`<- -> NHẢY CÚI KIẾM SKILL`).
   - Phím nhanh: `1 / 2 / 3 / 4` đổi tốc độ (`0.5x / 1x / 2x / 4x`), `V` bật/tắt tia cảm biến, `R` đổi seed map mới, `Space` tạm dừng.
2. **ĐẤU TRƯỜNG SO SÁNH 4 AI (1-Lane Arena)**:
   - Cho tối đa 4 mô hình AI (PPO vs ONNX vs Bot Luật) chạy đua cùng 1 màn hình, nhấn `Tab` để chuyển camera theo dõi từng con AI và xem bảng xếp hạng trực tiếp.
3. **XEM HUẤN LUYỆN PPO TRỰC TIẾP (Live Visual Training Studio)**:
   - Chọn cấp Curriculum (`Stage 0 / 1 / 2`), chọn số bước (`30k / 100k / 300k`), chọn học mới hay học tiếp từ checkpoint `.zip`.
   - Khung trái chiếu **hình ảnh thật 60 FPS** con Dino đang thử nghiệm chính bộ não mới nhất (tự đồng bộ sau mỗi chu kỳ rollout ~1024 bước) để bạn thấy tận mắt quá trình tiến hóa từ ngơ ngác đến vượt chướng ngại vật.
   - Khung phải vẽ **biểu đồ Reward thời gian thực**, tốc độ `steps/s`, tỷ lệ về đích, kèm nút **Tạm dừng**, **Lưu Checkpoint (.zip)** và **Xuất ONNX vào Game (1 chạm)**!
