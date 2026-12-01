# Hướng dẫn Đóng gói & Phát hành DinoRacer Ultimate (PC, Web & Google Play Store)

Tài liệu này hướng dẫn chi tiết cách xuất sản phẩm **DinoRacer Ultimate v1.0** ra 3 kênh phân phối thực tế.

---

## Bước 0: Nén nhạc nền để giảm ~90% dung lượng (Rất quan trọng!)
Hiện 2 file nhạc nền `.wav` (`music_menu.wav`, `music_gameplay.wav`) chiếm **34.4 MB**. Trước khi đóng gói phát hành, chạy:
```powershell
pip install soundfile
python tools/compress_audio.py
```
Sau khi có `music_menu.ogg` và `music_gameplay.ogg` (~3 MB), bạn có thể xóa hoặc di chuyển 2 file `.wav` lớn ra ngoài thư mục `assets/audio/music/` — `src/core/resources.py` đã tự động ưu tiên `.ogg`.

---

## Kênh 1: Xuất file tải về cho PC (Windows `.zip` Portable & `.exe` Installer)

1. Cài công cụ đóng gói:
   ```powershell
   pip install pyinstaller
   ```
2. Chạy script build tự động:
   ```powershell
   powershell -ExecutionPolicy Bypass -File build\build_pc.ps1
   ```
3. Kết quả trong `dist/`:
   - **`DinoRacer_Windows_Portable_v1.0.zip`**: Người khác tải về giải nén và bấm `DinoRacer.exe` chơi ngay (không cần cài Python!).
   - **`DinoRacer_Setup_v1.0.exe`** *(nếu máy có cài [Inno Setup 6](https://jrsoftware.org/isinfo.php))*: Bộ cài đặt chuẩn Windows có shortcut Desktop & Uninstaller.
4. **Nơi đăng miễn phí**:
   - **itch.io**: Tạo Game Page -> Upload `DinoRacer_Windows_Portable_v1.0.zip` (chọn Platform: Windows).
   - **GitHub Releases**: Tạo Release tag `v1.0.0` và đính kèm cả file `.zip` lẫn `DinoRacer_Setup_v1.0.exe`.

---

## Kênh 2: Đưa game lên mạng chơi trực tiếp trên Trình duyệt (Web HTML5/WASM)

Game đã được chuyển sang `async def main()` + `await asyncio.sleep(0)` và chạy AI bằng JSON thuần Python (không dùng `scikit-learn`/`psycopg2`/`pickle`).

1. Cài Pygbag:
   ```powershell
   pip install pygbag
   ```
2. Build bản Web:
   ```powershell
   powershell -ExecutionPolicy Bypass -File build\build_web.ps1
   ```
3. Kết quả nằm tại **`build/web/`**.
4. **Cách đưa lên mạng miễn phí**:
   - **itch.io (Khuyên dùng cho game indie)**: Nén nội dung `build/web/` thành `dinoracer_web.zip` -> Upload -> chọn *"This file will be played in the browser"* (kích thước viewport `1280 x 720`, bật Fullscreen button).
   - **Cloudflare Pages / GitHub Pages**: Upload thư mục `build/web/` để có đường link `https://...` chơi ngay trên PC & điện thoại (có sẵn nút cảm ứng tự động bật!).

---

## Kênh 3: Phát hành lên Google Play Store (Android `.aab`)

Cách nhanh, sạch và ổn định nhất cho phiên bản v1.0 là bọc bản Web PWA đã host HTTPS (từ Kênh 2) bằng **Trusted Web Activity (Bubblewrap)** hoặc **Capacitor Android** (bọc offline toàn bộ `build/web/` vào app):

### Quy trình tạo file `.aab` chuẩn bằng Capacitor:
1. Cài Node.js & Android Studio (Android SDK API 35+).
2. Tạo wrapper Android:
   ```bash
   mkdir android-wrapper && cd android-wrapper
   npm init -y
   npm install @capacitor/core @capacitor/cli @capacitor/android
   npx cap init "DinoRacer Ultimate" "com.dinoracer.ultimate" --web-dir ../build/web
   npx cap add android
   ```
3. Mở `android/app/src/main/AndroidManifest.xml`, khóa hướng màn hình ngang cho game:
   ```xml
   android:screenOrientation="sensorLandscape"
   ```
4. Mở trong Android Studio (`npx cap open android`) -> **Build -> Generate Signed Bundle / APK -> Android App Bundle (`.aab`)** -> tạo Upload Keystore (lưu giữ cẩn thận!).

### Checklist bắt buộc của Google Play Console:
- [ ] **Tài khoản Google Play Developer** (phí đăng ký 1 lần \$25).
- [ ] **Định dạng `.aab`** targeting **Android 15+ (API 35+)**, hỗ trợ `arm64-v8a`.
- [ ] **Privacy Policy URL**: Host file `docs/PRIVACY_POLICY.md` lên GitHub Pages / website của bạn và dán link vào mục App Content.
- [ ] **Data Safety Form**: Khai báo *"No, my app does not collect or share any user data"* (đúng với bản v1.0 Offline-First).
- [ ] **Content Rating (IARC)**: Khai báo game arcade thân thiện mọi lứa tuổi (`Everyone / PEGI 3`).
- [ ] **Tài sản Store**:
  - App Icon `512x512 PNG`: đã tạo sẵn tại `assets/images/ui/app_icon.png`.
  - Feature Graphic `1024x500 PNG`: chụp banner màn hình Menu hoặc gameplay kèm logo.
  - Ít nhất 4 ảnh chụp màn hình ngang (`1280x720`) của Classic, PVE vs AI, Skin Shop và Achievements.
- [ ] **Closed Testing (tài khoản cá nhân mới)**: Mời tối thiểu **12 người test thử liên tục trong 14 ngày** trước khi Google Play mở khóa nút xuất bản công khai (Production).
