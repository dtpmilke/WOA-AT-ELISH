# FlatOut 2 · x86

## Русский

Для временного сенсорного управления соберите панель из этого каталога командой `pwsh -File ./pad-build.ps1 -Out <существующая-папка>`. Нужны LLVM, заголовки MSVC и Windows SDK для x64 и ARM64. pad-x64.exe выполняет самотест без отправки клавиш. В интерактивном сеансе запускайте pad-arm64.exe с числовым PID запущенной FlatOut2.exe из той же папки, рабочий каталог должен быть доступен для создания нового touch.log. Кнопки видны при активной игре. GAS / UP и DOWN служат стрелками меню. CLOSE закрывает панель. При выходе из игры панель завершается. Для нового запуска сохраните прежний touch.log под другим именем.

Проверка на ПК. Нужны LLVM-MinGW UCRT, отдельный каталог результатов, исходный EXE и доверенная x32/d3d9.dll DXVK 1.10.3. Задайте абсолютные пути. Скрипт читает импорты игры, выполняет только собственный тест и локальную DLL. Используйте новую папку для каждого набора. Не запускайте в каталоге игры.

```powershell
./test.ps1 -Bin $llvmBin -Out $out -Dxvk $d3d9 -Game $flatoutExe
./kmt.ps1 -Bin $llvmBin -Out $out -DDK $winddk
```

Первый тест сверяет пакеты adapter_info, ib и submit, требует отказа без локальной DLL (2), затем проверяет красный треугольник, синий фон и Present (0). Проверьте имя GPU и журнал dxvk/frame_d3d9.log. Второй тест использует заголовки WDK из подготовленного include/winddk. Код 10 означает отсутствие KMD elish, 0 означает совпадение идентификатора, ABI и диапазона адресов. Запрос не проверяет отправку команд.

### Сборка экспериментального Turnip

PowerShell из tools/flatout-x86. Нужны Python 3.13 с зависимостями Mesa, Meson 1.12.1, Ninja, LLVM-MinGW UCRT (i686 и инструменты хоста), glslang, WDK 10.0.26100.0. Добавьте инструменты в PATH текущего процесса. Используйте архив Mesa 26.2.7 и распакованные DirectX-Headers 1.619.1. Все пути абсолютные, каталог сборки новый.

~~~powershell
./build.ps1 -Out $build -Archive $mesaTarXz -DirectXHeaders $dxHeaders
Push-Location $build
python "$tools/test_faults.py" mesa-26.2.7
i686-w64-mingw32-clang++ -std=c++17 -O2 -static "$tools/guard.cpp" -o guard.exe
./guard.exe
Pop-Location
~~~

Здесь $tools указывает на tools/flatout-x86. assemble.py проверяет SHA-256 архива и накладывает исходники ветки, prepare_wddm.py подключает WDDM, затем port_x86.py правит только временную копию. Сборка отключает Linux DRM, сжатые дампы RD, сетевую диагностику и дисковый кэш. Сохранены IR3 и Win32 WSI. По умолчанию включён sysmem, отключены UBWC и LRZ. Внешняя Win32-память не объявлена поддерживаемым расширением. При неопределённом завершении GPU освобождение буферов оставлено WDDM.

### Проверка на elish 18 декабря 2026 года

В загрузке №32 Windows ARM64 26300 тест frame.exe x86 отрисовал один кадр 64×64 через DXVK 1.10.3 и Turnip Adreno (TM) 650. Получены center=ff0000, corner=0000ff, Present=0x00000000 и код выхода 0. Загрузчик выбрал локальную libvulkan_freedreno.dll SHA-256 FB99F68AE5A8B7A58282B3C13EEB92A99F26576B9971885C6B576BDD0AEE78C9. В FlatOut 2 на старой DLL пользователь наблюдал синий оттенок и 15–18 FPS в гонке при 2560×1600. Старый тест читал цвета до показа кадра.

В загрузке №33 x86 Turnip с SHA-256 45182D99A4D324AA2FFC04B26C1F1A6BF5DF49F12E48CDBC48AF653D292A8449 объявляет для окна только BGRA. DXVK 1.10.3 предпочитал RGBA при наличии обоих вариантов. Путь GDI копирует байты в 32-битный BI_RGB без перестановки каналов. В интерактивном сеансе frame.exe --check-gdi с отключённым HUD подтвердил B8G8R8A8_UNORM и после Present прочитал из окна центр 255,0,0 и угол 0,0,255. Для теста нужна видимая свободная область 64×64 в левом верхнем углу.

test.ps1 также сравнивает на ПК вывод в DC в памяти и обрабатывает строки с дополнением.

Запускайте проверку в интерактивном сеансе Windows. Из сеанса SSH без рабочего стола инициализация WSI вернула -3. В первоначальной сборке создание устройства останавливалось на pthread_condattr_setclock с CLOCK_MONOTONIC. Для WDDM оставлены часы по умолчанию. Ожидание с абсолютным сроком использует только KGSL, который в эту сборку не входит. Для проверки совместимости winpthreads запустите в каталоге результатов команды ниже, где $tools указывает на tools/flatout-x86.

~~~powershell
i686-w64-mingw32-clang.exe -static -O2 "$tools/clocktest.c" -o clocktest.exe -lwinpthread
./clocktest.exe
~~~

### Нативный режим A650

В загрузке №34 на elish проверены DXVK 1.10.3 и GMEM при 2560×1600. В двух кадрах D24X8 с 320 вызовами на кадр проверено 8 192 000 пикселей, ошибок нет. Сохранён путь SYSMEM для отдельного простого прохода. В журнале FlatOut 2 также есть render=GMEM. Измерение прироста FPS требует сравнения одинаковых участков гонки.

В x86 WDDM по умолчанию остаётся SYSMEM. Чтобы разрешить выбор GMEM для отдельных проходов, задайте ELISH_TU_GMEM=1 только в окружении тестового процесса. Поддерживается идентификатор 0x06050002 с ABI 1 и точными границами VA. Сохраняется размер из KMD (сейчас 1024 КиБ). Для A650 Gen3 база GMEM равна нулю. Сверка с Linux — [параметры](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/adreno_gpu.c), [каталог](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/a6xx_catalog.c), [инициализация UCHE](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/msm/adreno/a6xx_gpu.c). Увеличения бюджета KMD до каталожного значения 1152 КиБ нет. UBWC и LRZ остаются выключенными. Прежний эксперимент ELISH_TU_FULL и переопределение TU_GMEM в этой x86 сборке не действуют.

В отдельной тестовой папке после проверки ICD и loader выполните frame.exe --check-gdi и frame.exe --native-depth в разных процессах с локальным манифестом. Второй тест рисует два кадра D24X8 по 320 вызовов в 2560×1600 и проверяет каждый пиксель до Present. В окружении только теста глубины можно задать TU_AUTOTUNE_FLAGS=big_gmem для предпочтения GMEM в крупных проходах. Сохраняйте stderr. Нужны два errors=0 и запись render=GMEM с числом вызовов. Строка policy=eligible подтверждает только разрешение режима. TU_DEBUG=sysmem имеет приоритет. Для возврата к базовому режиму запустите новый процесс без ELISH_TU_GMEM. Условия запуска на устройстве описаны в регламенте проекта.

### Проверка пакета

В отдельной папке нужны libvulkan_freedreno.dll, turnip-x86.json и icd.exe. Тест icd.exe напрямую проверяет ICD. Код 10 означает отсутствие elish. Для icd.exe --loader нужен доступный процессу системный x86 vulkan-1.dll. Версия 1.4.357.0 на ПК вернула VkResult -3 при отсутствии подходящих GPU (код теста 11). Проверьте журнал, иные ошибки также могут дать код 11. На elish ожидается 0 в обоих случаях. Манифест выбирается только для процесса. DLL нельзя переименовывать в vulkan-1.dll или d3d9.dll.

check.ps1 проверяет сначала оба пути обнаружения. Только после отдельного допуска для теста кадра можно добавить аргумент -Frame, frame.exe из test.ps1 и проверенную x32/d3d9.dll DXVK 1.10.3. Критерии — Turnip 650 в журнале, ff0000 и 0000ff, Present 0. Без подходящего адаптера запуск кадра пропускается. Игра требует ещё d3dx9_30.dll. Загрузка на ПК не подтверждает кадр, видимый вывод или заезд на планшете.

## English

On elish boot 34, two 2560×1600 D24X8 frames used GMEM with zero mismatches across 8,192,000 pixels. FlatOut 2 also logged GMEM. A repeatable FPS gain has not been established. ELISH_TU_GMEM=1 permits tiled rendering within the KMD budget. Default SYSMEM, UBWC and LRZ disabled. Run frame.exe --native-depth at 2560×1600. Require both frames to pass and look for render=GMEM on stderr. An eligible policy alone does not prove tiled execution.

Build with pad-build.ps1 -Out pointing to an existing directory (LLVM, MSVC headers, x64 and ARM64 Windows SDK). Run pad-x64.exe for a no-input self-test. Place pad-arm64.exe beside FlatOut2.exe and pass the running game PID in the interactive session. Use a writable working directory with no existing touch.log. GAS / UP and DOWN navigate menus. CLOSE exits the overlay. It hides when the game loses focus and exits with the game.

Use the PowerShell commands above with a fresh build directory, Mesa 26.2.7, DirectX-Headers 1.619.1, WDK 10.0.26100.0 and LLVM-MinGW UCRT. The i686 ICD builds. Both direct discovery and the 32-bit Windows Vulkan loader reach the KMT adapter query on the PC. No elish adapter yields direct exit 10. The loader can return -3 (probe exit 11). Run check.ps1 in isolation. A frame requires both probes to detect Adreno 650 and the optional DXVK 1.10.3 x32 and frame.exe files. On elish, an interactive x86 DXVK 1.10.3 test rendered a 64×64 frame with correct pixels and Present 0. WDDM uses the default condition variable clock. The SSH session alone failed WSI initialization. FlatOut 2 ran with swapped red and blue channels on the original build. With BGRA-only surfaces, frame.exe --check-gdi verified the window pixels after Present on elish. Disable the HUD for this test.

## 中文

第 34 次启动时，A650 在 2560×1600 下使用 GMEM 渲染了两帧 D24X8，8,192,000 个像素全部正确。FlatOut 2 日志也确认使用 GMEM。帧率提升仍需同一赛道对比。ELISH_TU_GMEM=1 允许在 KMD 报告的容量内使用分块渲染。默认使用 SYSMEM，关闭 UBWC 和 LRZ。用 frame.exe --native-depth 测试 2560×1600，两帧均需通过并检查标准错误中的 render=GMEM。仅有 eligible 不能证明实际使用了 GMEM。

使用 pad-build.ps1 -Out 指定现有目录来构建，需安装 LLVM、MSVC 头文件及 x64 和 ARM64 Windows SDK。pad-x64.exe 自检时不会发送按键。将 pad-arm64.exe 放在 FlatOut2.exe 同一目录，在交互会话中以游戏进程 PID 为参数启动。工作目录必须可写且没有同名 touch.log。用 GAS / UP 和 DOWN 选择菜单项。CLOSE 关闭面板。游戏失去焦点时面板隐藏，退出游戏后面板自动关闭。

请在新的目录中使用上述命令，依赖 Mesa 26.2.7、DirectX-Headers 1.619.1、WDK 10.0.26100.0 和 LLVM-MinGW UCRT。i686 ICD 已编译成功。直接加载和 Windows 32 位 Vulkan 加载器均可在电脑上查询 KMT 适配器。没有 elish 时，直接测试返回 10，加载器可能返回 -3（测试程序返回 11）。请在独立目录中运行 check.ps1。仅当两项检测都找到 Adreno 650 后，才可使用 DXVK 1.10.3 x32 和 frame.exe 测试一帧。在平板的交互式桌面会话中，DXVK 1.10.3 通过 Turnip Adreno 650 成功渲染一帧 64×64 图像，两个像素正确，Present 返回 0。WDDM 使用默认条件变量时钟。仅通过 SSH 启动时 WSI 初始化失败。旧版本运行 FlatOut 2 时红蓝通道互换。仅公开 BGRA 格式后，已在平板上通过 frame.exe --check-gdi 验证 Present 后的窗口像素。测试时请关闭 HUD。
