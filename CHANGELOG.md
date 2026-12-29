# CHANGELOG

## v1.0-hybrid (2026-12-29)

```
[База и архитектура]
- Основа устройства: Xiaomi 14T (degas / EEA), HyperOS 3.0 OS3.0.306.0.WNEEUXM
  (Android 16, стоковый MediaTek GRF вендор UP1A / API 34 / arm64-v8a 64-only)
- Системная база донора: Nothing OS 5.0 (Android 17), Galaxian_C5.0-261215-1801
  (нативная MediaTek MSSI 64-only сборка с родным MTK RIL/IMS/Bluetooth/PQ)
- Гибридные фичи от Nothing Phone (3) (Metroid_C5.0-261127-1550):
  - EssentialApps (com.nothing.essentialapps v1.0.42) + hidden-api sysconfig
  - Google AICorePrebuilt (com.google.android.aicore)
  - Кастомная битовая маска ro.build.nothing.feature.diff.device.degas:
    + NTF_MTK=1, NTF_QCOM=0 (чистые MediaTek-ветки без Qualcomm-спама)
    + NTF_ALL_DAY_AOD=1, NTF_AUDIO_STEPLESS_VOLUME=1, NTF_ESSENTIAL_VOICE=1
    + NTF_FLIP_TO_RECORD=1, NTF_SLIDE_CURVE=1, NTF_DISPLAY_UH_REFRESH=1 (144 Гц!)
    + NTF_LINEAR_VIBRATOR=1, NTF_LAUNCH_ANIMATION_IMPROVE_FEATURE=1
    - NTF_KEYGUARD_MAGAZINE_ADS=0 (вырезана реклама экрана блокировки)
    - NTF_GLYPH_*=0, NTF_CONN_NFC_MUTUAL_WLC=0 (выключены несуществующие LED/WLC)
    - NTF_SUPPORT_BACKGROUND_BLUR_LITE=0 (полноценный аппаратный блюр и анимации)

[Аппаратные патчи под Xiaomi 14T (degas)]
- Вибромотор (X-axis линейный Awinic):
  - Патч Android 17 libvibratorservice.so (connectHal @0xe454 и tryReconnect @0xecd4):
    подключение напрямую к стоковому ODM HAL IVibrator/vibratorfeature
  - Добавлен <instance>vibratorfeature</instance> в compatibility_matrix.8.xml
- Дисплей 144 Гц, вырез, яркость и HBM:
  - Заводской display_id_4627039422300187648.xml от OS3.0.306.0.WNEEUXM
    (калибровка 2–4500 нит, HBM, SDR/HDR)
  - Подписанные v3 RRO-оверлеи (DegasFrameworkResOverlay, DegasSystemUIOverlay,
    DegasSettingsOverlay): статус-бар 102px, вырез M 0,0 H -39 V 102 H 39 V 0 H 0 Z,
    скругления 106px, 144 Гц (high_refresh_rate_uh=144), power_profile 5000 мА·ч
    под Dimensity 8300-Ultra, чистая шторка QS без мёртвой плитки Glyph
  - Заводские тайминги SurfaceFlinger degas (debug.sf.*), FUSE passthrough,
    mtk_perf_fast_start_win=1, hwui 200 МБ, 480 DPI
- Bluetooth, модем и аудио:
  - Нативный MediaTek Bluetooth APEX из Galaxian (без бага Qualcomm A2DP offload!)
  - Нативный MediaTek RIL/IMS/VoLTE (ImsService, mediatek-ims-*, MtkTeleService)
- Камера:
  - Удалена несовместимая Nothing Camera (NTCamera)
  - Вшита чистая Camera2/CameraX-камера GrapheneOS Camera v95 (SDK 37)
  - Настроен vendor.camera.aux.packagelist под доступ к ширик/телевик для GCam/Leica APK
- SELinux, VINTF и сборка:
  - Удалено 60 дубликатов MediaTek radio из system_ext_service_contexts (0 коллизий)
  - Объединённая политика Android 17 + degas vendor 34.0 проверена реальным secilc (0 ошибок)
  - EROFS lz4hc,9 пересобраны с точными fs_config, file_contexts и свежим mtime
  - Удалены NothingOfflineOtaUpdate (защита от кирпича OTA), MobileFeliCa*, телеметрия Nothing
  - Флешеры flash-all.sh / flash-all.bat автоматически удаляют mi_ext (освобождая ~932 МБ
    в super и предотвращая наложение HyperOS поверх Nothing OS) и отключают AVB на vbmeta
```
