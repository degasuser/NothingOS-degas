# Nothing OS 5.0 Hybrid for Xiaomi 14T (`degas`)

Неофициальный гибридный порт **Nothing OS 5.0 (Android 17)** для **Xiaomi 14T (`degas`, MediaTek Dimensity 8300-Ultra)** поверх стоковой базы **HyperOS 3.0 `OS3.0.306.0.WNEEUXM`**.

- **Системная база**: Nothing Phone (3a) Lite (`Galaxian_C5.0-261215-1801`, Android 17, нативная 64-bit MediaTek MSSI архитектура)
- **Флагманские фичи и приложения**: Nothing Phone (3) (`Metroid_C5.0-261127-1550`) — `EssentialApps`, `AICorePrebuilt`, All-Day AOD, Stepless Volume, Essential Voice, Flip to Record, Slide Curve, полноразмерный аппаратный блюр и анимации (реклама экрана блокировки и Glyph-мусор вырезаны)
- **Вендор и прошивка модема/ядра**: сток **Xiaomi 14T `OS3.0.306.0.WNEEUXM`** (EEA, `vendor`/`odm`/`boot`/`init_boot`/`vendor_boot` не трогаются)

---

## Что сделано для плавности и совместимости

1. **Нативный MediaTek-стек (без Qualcomm-костылей)**:
   - В отличие от прямого порта со Snapdragon Phone (3), здесь родные MediaTek `ImsService` / `mediatek-ims-*` / `MtkTeleService` / `MtkTelephonyProvider` и нативный MediaTek Bluetooth APEX (без бага Qualcomm VSC A2DP offload в наушниках).
   - 100% совпадение ABI (`arm64-v8a`, `64-only`) и `VNDK v34` с `degas`.
2. **Линейный X-axis вибромотор (`IVibrator/vibratorfeature`)**:
   - Пропатчен нативный Android 17 `libvibratorservice.so` (`connectHal` и `tryReconnect`) для прямого подключения к стоковому Xiaomi ODM HAL `IVibrator/vibratorfeature` + обновлён VINTF `compatibility_matrix.8.xml`.
3. **Экран 144 Гц, вырез, яркость и HBM**:
   - Вшит заводской `display_id_4627039422300187648.xml` от `OS3.0.306.0.WNEEUXM` (калибровка 2–4500 нит, HBM, SDR/HDR).
   - Собраны и подписаны v3 RRO-оверлеи (`DegasFrameworkResOverlay`, `DegasSystemUIOverlay`, `DegasSettingsOverlay`): статус-бар `102px`, вырез фронтальной камеры, скругления `106px`, нативный режим `144 Гц` (`NTF_DISPLAY_UH_REFRESH=1`, `high_refresh_rate_uh=144`), `power_profile.xml` (5000 мА·ч, Dimensity 8300-Ultra), чистые плитки QS без Glyph.
   - Заводские тайминги `SurfaceFlinger` (`debug.sf.*`), `FUSE passthrough`, `ro.mtk_perf_fast_start_win=1`, `480 DPI`, отключена фоновая телеметрия Nothing.
4. **Камера**:
   - Несовместимая `NTCamera` удалена.
   - Вшита чистая и быстрая Camera2-камера **GrapheneOS Camera v95** (Android 17 / SDK 37).
   - Прописан `vendor.camera.aux.packagelist` для доступа к ширику и телевику в **GCam / Leica Camera APK**.
5. **Безопасность и верификация**:
   - Объединённая SEPolicy (`Nothing OS 5.0 Android 17` + `degas vendor 34.0` + `odm`) скомпилирована и проверена реальным `secilc` без единой ошибки.
   - Удалено 60 дублирующихся записей `service_contexts` и проверено 0 коллизий в `property_contexts` / `service_contexts` / `hwservice_contexts`.
   - Удалён `NothingOfflineOtaUpdate` (чтобы случайное OTA не окирпичило 14T).
   - EROFS (`lz4hc,9`) пересобраны с точными `fs_config`, `file_contexts` и свежим `mtime`.

---

## Установка (Русский)

> **ВАЖНО:** Эта сборка собрана и верифицирована программно (`secilc`, `fsck.erofs`, `aapt2`, `apksigner`, `objdump`), но **не тестировалась на физическом Xiaomi 14T по USB**. Обязательно сделайте бэкап данных перед прошивкой и держите под рукой стоковую Fastboot-прошивку `OS3.0.306.0.WNEEUXM` для отката!

### Требования
1. **Xiaomi 14T (`degas`)** с **разблокированным загрузчиком** (не блокируйте загрузчик!).
2. Установленная стоковая база **`OS3.0.306.0.WNEEUXM`** (HyperOS 3.0 EEA). Если у вас другая версия — сначала прошейте сток `OS3.0.306.0.WNEEUXM` через MiFlash / Fastboot.
3. Установленный свежий `fastboot` из [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools).

### Шаги прошивки
1. Скачайте все части архива релиза (`NothingOS5-degas-v1.0-hybrid.7z.001`, `.002`, `.003`, ...) из раздела **Releases** и распакуйте `7-Zip` (открыв `.001`) в одну папку.
2. Переведите телефон в режим **Fastboot / Bootloader** (выключите телефон, затем зажмите `Питание + Громкость Вниз`) и подключите к ПК.
3. Запустите флешер из распакованной папки:
   - **Windows**: `flash-all.bat`
   - **Linux / macOS**: `chmod +x flash-all.sh && ./flash-all.sh`
4. Скрипт сам:
   - проверит SHA256-суммы образов и что подключён именно `degas`;
   - отключит AVB/dm-verity на стоковых `vbmeta`, `vbmeta_system`, `vbmeta_vendor`;
   - перезагрузит телефон в **`fastbootd`**;
   - удалит раздел `mi_ext` (освобождая ~932 МБ в `super` и убирая HyperOS-наложения поверх Nothing OS) и неактивный слот;
   - прошьёт `system.img`, `system_ext.img`, `product.img`;
   - предложит сделать **`fastboot -w`** (wipe data — **ОБЯЗАТЕЛЬНО** при переходе с HyperOS!).
5. Первая загрузка занимает 3–5 минут.

### Root (опционально)
Root не вшит. Для Magisk / KernelSU Next пропатчите стоковый `init_boot.img` из `OS3.0.306.0.WNEEUXM` и прошейте через `fastboot flash init_boot patched_init_boot.img`.

### Откат на сток
Прошейте официальную Fastboot-прошивку `OS3.0.306.0.WNEEUXM` (`flash_all.bat` / `flash_all.sh` без блокировки загрузчика).

### Если что-то пошло не так / отладка
Соберите логи и откройте Issue:
```bash
adb logcat -b all -d > logcat.txt
adb shell dmesg > dmesg.txt
```
(В случае bootloop с кастомным рекавери TWRP можно забрать `/sys/fs/pstore/console-ramoops*` и `/data/tombstones/`.)

---

## Reproducible Build (`port.sh`)

Все скрипты, оверлеи и бинарный патчер лежат в этом репозитории:
- `overlays/` — исходники 3 RRO-оверлеев (`DegasFrameworkResOverlay`, `DegasSystemUIOverlay`, `DegasSettingsOverlay`)
- `scripts/build_overlays.sh` — компиляция (`aapt2`), выравнивание (`zipalign`) и подпись v3 (`apksigner`)
- `scripts/patch_vibrator.py` — ARM64 патч `libvibratorservice.so` под `IVibrator/vibratorfeature` + проверка `objdump`
- `scripts/apply_port.py` — полная сборка гибрида, расчёт 168-битной маски `NtFeatures`, очистка `service_contexts`/VINTF, синхронизация `fs_config`/`file_contexts`
- `port.sh` — полный конвейер пересборки от распаковки до проверенных `fsck.erofs` образов

---

## Credits & Disclaimer
- Firmware archives: [spike0en/nothing_archive](https://github.com/spike0en/nothing_archive), [XM Firmware Updater](https://xmfirmwareupdater.com)
- Device hardware reference: [degasuser/device_xiaomi_degas](https://github.com/degasuser/device_xiaomi_degas)
- Camera fallback: [GrapheneOS Camera](https://github.com/GrapheneOS/Camera)
- EROFS tools: [sekaiacg/erofs-utils](https://github.com/sekaiacg/erofs-utils)

Nothing OS is property of Nothing Technology Limited. HyperOS is property of Xiaomi Inc. Unofficial community port — flash at your own risk.
