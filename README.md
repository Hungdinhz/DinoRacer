# DinoRacer Ultimate v1.0

Game khủng long chạy tốc độ (Arcade Runner) đa chế độ, hỗ trợ **chơi đơn (Classic / Time Attack / Endless)**, **Đấu AI (NEAT / Supervised / Hybrid)**, **2 người chơi trên cùng máy (PVP)**, **Cửa hàng Skin mở khóa bằng Xu**, **17 Thành Tựu**, **Song ngữ Việt / Anh**, **Nút cảm ứng Mobile/Web** và sẵn sàng đóng gói phát hành lên **PC (`.exe`/`.zip`)**, **Web (HTML5/WASM)** và **Google Play Store (`.aab`)**.

---

## Tính năng nổi bật

- **5 Chế độ chơi đồng bộ hoàn chỉnh**:
  - **Classic**: Vượt chướng ngại vật, ăn vật phẩm (Xu, Khiên bảo vệ + 1s bất tử, Giày tăng tốc, x2 Xu, Kiếm chém đá), chạm mốc 1500 điểm để chiến thắng.
  - **Time Attack**: Đua điểm với đồng hồ đếm ngược theo độ khó (Dễ 120s / Thường 90s / Khó 60s).
  - **Endless**: Chạy vô tận, tốc độ tăng dần, chinh phục kỷ lục.
  - **PVE (VS AI)**: Đấu chia đôi màn hình với **NEAT AI**, **Supervised AI** hoặc **Hybrid AI** chạy bằng trọng số JSON thuần Python (siêu nhẹ, không cần `scikit-learn` hay `pickle`).
  - **PVP (2 Players)**: Thi đấu 2 người trực tiếp trên cùng một máy.
- **Chuẩn sản phẩm thực tế**:
  - Vật lý **Delta-Time** ổn định ở mọi FPS, có **Jump Buffer**, **Coyote Time**, **Fast-Fall** và **Pixel-Perfect Collision**.
  - **Virtual Resolution `1280x720`** tự co giãn giữ tỷ lệ khi kéo cửa sổ hoặc bấm `F11` Fullscreen, hỗ trợ HiDPI.
  - **Offline-First Storage**: Lưu tự động Cài đặt (âm lượng Music/SFX, độ khó, ngôn ngữ, skin), Kỷ lục, Xu và 17 Thành Tựu trong thư mục User Data của hệ điều hành (`%APPDATA%\DinoRacer`).
  - **AI Lab (bản PC)**: Tích hợp sẵn công cụ huấn luyện NEAT trực quan và Supervised Learning.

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
  - `Space` / `↑` / `W`: Nhảy (giữ lâu để nhảy cao hơn)
  - `↓` / `S`: Cúi (hoặc Rơi nhanh khi đang trên không)
  - `T`: Chém kiếm (khi đang có kiếm)
  - `P` / `ESC`: Tạm dừng (Pause)
  - `F11`: Bật / tắt Toàn màn hình
- **Người chơi 2 (PVP)**: `W` (Nhảy), `S` (Cúi), `F` (Chém kiếm).
- **Cảm ứng (Mobile / Web)**: Tự động hiện nút ảo `CÚI`, `NHẢY`, `KIẾM` và `PAUSE`.

---

## Đóng gói & Phát hành (PC / Web / Google Play)

Xem hướng dẫn từng bước chi tiết tại [docs/RELEASE_GUIDE.md](docs/RELEASE_GUIDE.md).
- **Build PC (`.zip` / `.exe`)**: `powershell -ExecutionPolicy Bypass -File build\build_pc.ps1`
- **Build Web (Pygbag WASM)**: `powershell -ExecutionPolicy Bypass -File build\build_web.ps1`
- **Chính sách quyền riêng tư (Google Play)**: [docs/PRIVACY_POLICY.md](docs/PRIVACY_POLICY.md)
