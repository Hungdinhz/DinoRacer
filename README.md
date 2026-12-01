# DinoRacer Ultimate v2.0

Game khủng long chạy tốc độ (Arcade Runner) đa chế độ với kiến trúc phân tầng chuẩn, hỗ trợ **chơi đơn (Classic / Time Attack / Endless)**, **Đấu AI (NEAT / Supervised / Hybrid)**, **2 người chơi trên cùng máy (PVP)**, **5 Bản Đồ Chủ Đề (kèm Endless Auto-Cycle & hiệu ứng thời tiết)**, **8 Skin Nhân Vật có kỹ năng bị động**, **9 Vật Phẩm**, **22 Thành Tựu**, **Song ngữ Việt / Anh**, **Nút cảm ứng Mobile/Web** và sẵn sàng đóng gói phát hành lên **PC (`.exe`/`.zip`)**, **Web (HTML5/WASM)** và **Google Play Store (`.aab`)**.

---

## Tính năng nổi bật

- **5 Chế độ chơi đồng bộ hoàn chỉnh**:
  - **Classic**: Vượt chướng ngại vật, thu thập 9 loại vật phẩm, chạm mốc 1500 điểm để chiến thắng.
  - **Time Attack**: Đua điểm với đồng hồ đếm ngược theo độ khó (Dễ 120s / Thường 90s / Khó 60s).
  - **Endless**: Chạy vô tận, tốc độ tăng dần, hỗ trợ **Auto-Cycle** tự động chuyển qua 5 bản đồ mỗi 300 điểm.
  - **PVE (VS AI)**: Đấu chia đôi màn hình với **NEAT AI**, **Supervised AI** hoặc **Hybrid AI** chạy bằng trọng số JSON thuần Python (siêu nhẹ, không cần `scikit-learn` hay `pickle`), có 3 mức độ khó AI rõ rệt và tùy chọn 2 làn **Giống Nhau (SharedTrack)** / **Khác Nhau**.
  - **PVP (2 Players)**: Thi đấu 2 người trực tiếp trên cùng một máy với tùy chọn bản đồ giống hoặc khác nhau.
- **Nội dung phong phú**:
  - **5 Bản đồ chủ đề**: Thung Lũng Cổ Đại, Sa Mạc Hoàng Hôn (bụi cỏ lăn), Hang Núi Lửa (hồn lửa bay), Sông Băng Cực Quang (trọng lực nhẹ), Thành Phố Neon 2099 (cổng laser).
  - **8 Skin nhân vật** mở khóa bằng Xu: mỗi skin có độ hiếm, vệt chạy trail và kỹ năng bị động riêng.
  - **9 Vật phẩm**: Xu (chuỗi 3–5 xu), Khiên bảo vệ, Giày tăng tốc, x2 Xu, Kiếm chém vật cản, Nam Châm hút xu, Đồng Hồ làm chậm (Slow-Mo), Cánh Nhảy Kép (Double Jump), Rương Bí Ẩn.
- **Chuẩn sản phẩm & kiến trúc sạch**:
  - Phân tầng rõ ràng: `config/`, `src/core/`, `src/entities/`, `src/ai/`, `src/gameplay/`, `src/ui/` (xem chi tiết tại [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)).
  - Vật lý **Delta-Time**, **Jump Buffer**, **Coyote Time**, **Fast-Fall** và **Pixel-Perfect Collision**.
  - **Virtual Resolution `1280x720`** tự co giãn giữ tỷ lệ, hỗ trợ HiDPI, Pause Quick Settings và **Offline-First Storage** (`%APPDATA%\DinoRacer`, atomic JSON + HMAC-SHA256).

---

## Cài đặt & Chạy nhanh

### Chạy để chơi (chỉ cần Pygame):
```bash
pip install -r requirements.txt
python main.py
```

### Chạy kiểm thử tự động & phát triển / đóng gói:
```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

### Bảng điều khiển:
- **Chơi đơn / PVE / Người chơi 1 (PVP)**:
  - `Space` / `↑` / `W`: Nhảy (giữ lâu để nhảy cao hơn; nhấn lần 2 trên không khi có buff Nhảy Kép)
  - `↓` / `S`: Cúi (hoặc Rơi nhanh khi đang trên không)
  - `T`: Chém kiếm (khi đang có kiếm)
  - `P` / `ESC`: Tạm dừng (Pause & Quick Settings)
  - `F11`: Bật / tắt Toàn màn hình
- **Người chơi 2 (PVP)**: `W` (Nhảy), `S` (Cúi), `F` (Chém kiếm).
- **Cảm ứng (Mobile / Web)**: Tự động hiện nút ảo `CÚI`, `NHẢY`, `KIẾM` và `PAUSE`.

---

## Đóng gói & Phát hành (PC / Web / Google Play)

- **Kiến trúc dự án**: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Hướng dẫn phát hành chi tiết**: [docs/RELEASE_GUIDE.md](docs/RELEASE_GUIDE.md)
- **Build PC (`.zip` / `.exe`)**: `powershell -ExecutionPolicy Bypass -File build\build_pc.ps1`
- **Build Web (Pygbag WASM)**: `powershell -ExecutionPolicy Bypass -File build\build_web.ps1`
- **Chính sách quyền riêng tư (Google Play)**: [docs/PRIVACY_POLICY.md](docs/PRIVACY_POLICY.md)
