# Выбор технологий для Windows MVP

Срез M0 на 26.12.2026 · [Архитектура](../architecture/decisions.md) · [Риски](technical-risks.md)

**Рекомендация для прототипа** — обычный CPython 3.15.3 на Windows 10 и 11 x86-64, uv, asyncio, telnetlib3, сравнение SDL3 и SDL2 с соответствующими TTF и Mixer, прямой NVDA Controller Client и сравнительный тест Tolk. Для поставки проверить каталог с встраиваемым CPython. Выбор обусловлен доступностью исходных API из Python и необходимостью загружать пакеты после установки.

В таблицах версии, лицензии и API — сведения авторов и наблюдения по артефактам. Оценка зрелости и выбор — инженерное суждение. Номера отражают исследованный срез, совместный lock и испытания ABI предстоят. Дата релиза не даёт гарантии сопровождения. Ссылки PyPI ведут на конкретные публикации, для SDL также выполнены ограниченные пробы запуска.

## Интерпретатор и среда

| Вариант и источник | Подтверждено | Оценка |
|---|---|---|
| [CPython](https://devguide.python.org/versions/), [лицензия PSF](https://docs.python.org/3.15/license.html) | 3.15 выпущен в октябре 2026, горизонт поддержки до октября 2031. Для 3.14 — октябрь 2030, 3.13 — октябрь 2029, 3.12 — октябрь 2028, 3.11 — октябрь 2027 | Единственная целевая ветка Cogiterm — 3.15. Для разработки, CI и portable-сборки выбрана [3.15.3](https://www.python.org/downloads/release/python-3153/). |
| [Сборки без GIL](https://docs.python.org/3.15/howto/free-threading-python.html) | Расширения должны поддерживать этот режим, импорт может вернуть GIL | Исключить из первой матрицы. Преимущество для однопоточной модели состояния не показано. |
| [uv 0.14.0](https://pypi.org/project/uv/0.14.0/), [lock и sync](https://docs.astral.sh/uv/concepts/projects/sync/) | MIT или Apache-2.0, Windows x64, uv.lock, проверка --locked | Активно меняющийся инструмент. Закрепить версию в CI, хранить pyproject и lock вместе. Для разработки — uv sync --locked. [pip](https://pip.pypa.io/en/stable/topics/repeatable-installs/) с хешами — зрелый резерв при несовместимости. Не требовать глобальную установку uv на машине игрока. |
| [asyncio](https://docs.python.org/3.15/library/asyncio-platforms.html) | Стандартная библиотека, на Windows по умолчанию Proactor, у него нет add_reader/add_writer | Достаточно для TCP и таймеров. SDL опрашивать в главном потоке. Дополнительный цикл и мост между циклами оправданы только измеренной задержкой. |
| [tomllib](https://docs.python.org/3.15/library/tomllib.html) | Чтение TOML без записи | Подходит для начальной конфигурации. Для сохранения с комментариями проверить [TOML Kit](https://github.com/python-poetry/tomlkit) MIT. Запись настроек отделить от кода расширений. |

## SDL2 или SDL3 для Cogiterm

**Рекомендация M0.** Сохранить SDL3 основным кандидатом для нового клиента, а SDL2 проверить на равных в M01. SDL2 проще комплектовать с Python и быстрее завершила короткую локальную пробу. Для многолетнего развития важны сопровождение, обработка шрифтов и стоимость будущего перехода. Если PySDL3 мешает надёжной автономной поставке либо не проходит обязательные проверки на одной из двух ОС, SDL2 — работоспособный кандидат для MVP. Выбор версии пока открыт.

### Что меняется для пользователя и разработчика

| Задача | SDL2 | SDL3 | Значение для Cogiterm |
|---|---|---|---|
| Сопровождение | [Classic 2.32.10](https://github.com/libsdl-org/SDL/releases/tag/release-2.32.10). По [позиции команды SDL](https://github.com/libsdl-org/sdl2-compat) ветка получает отдельные исправления с перспективой прекращения формальных выпусков | Актуальное направление разработки. Есть [руководство миграции](https://wiki.libsdl.org/SDL3/README-migration) | У нового проекта нет накопленного SDL2-кода. Переход впоследствии затронет события, аудио, владение ресурсами и обработку результатов вызовов. |
| Установка на Windows | [PySDL2 0.9.17](https://pypi.org/project/PySDL2/0.9.17/) и [pysdl2-dll 2.32.10](https://pypi.org/project/pysdl2-dll/2.32.10/) дают два wheel, включая win_amd64. [Можно задать PYSDL2_DLL_PATH](https://pysdl2.readthedocs.io/en/latest/integration.html) | Beta-обёртка, отдельные архивы DLL, зависимости загрузчика и настройка автономного импорта | Преимущество SDL2 по простоте установки. В обоих случаях проверить состав, лицензии и реальный путь каждой DLL на Windows 10 и 11 x86-64. |
| Клавиатура и IME | [SDL_TextInputEvent](https://wiki.libsdl.org/SDL2/SDL_TextInputEvent) содержит фиксированный UTF-8 буфер. Длинный ввод может прийти несколькими событиями. Есть [область IME](https://wiki.libsdl.org/SDL2/SDL_SetTextInputRect) | [SDL_TextInputEvent](https://wiki.libsdl.org/SDL3/SDL_TextInputEvent) передаёт указатель на UTF-8, [область ввода](https://wiki.libsdl.org/SDL3/SDL_SetTextInputArea) задаётся для окна с указанием курсора | У SDL3 удобнее управление вводом по окнам. Для обеих копировать текст в Python сразу, собирать графемы в EditableBuffer, проверять длинную композицию, кириллицу и AltGr. |
| Отрисовка истории | [SDL2_ttf 2.24.0](https://github.com/libsdl-org/SDL_ttf/releases/tag/release-2.24.0), [UTF-8 в поверхность](https://wiki.libsdl.org/SDL2_ttf/TTF_RenderUTF8_Blended). Для renderer можно кэшировать текстуры строк | [TTF_CreateText](https://wiki.libsdl.org/SDL3_ttf/TTF_CreateText) и цепочки fallback-шрифтов | SDL3 удобнее для смешанных алфавитов. В обоих вариантах ограничивать кэш видимыми строками и небольшим запасом. ANSI-стили, выделение и семантика хранятся в модели. |
| DPI и перенос между мониторами | [Размер вывода renderer](https://wiki.libsdl.org/SDL2/SDL_GetRendererOutputSize) сопоставляется с размером окна | [Раздельные понятия масштаба, координат окна и плотности пикселей](https://wiki.libsdl.org/SDL3/README-highdpi) | В обеих ветках проверить пересчёт курсора, размера шрифта и переносов при смене монитора. |
| Звуковые события | [SDL2_mixer 2.8.2](https://github.com/libsdl-org/SDL_mixer/releases/tag/release-2.8.2) и [Mix_PlayChannel](https://wiki.libsdl.org/SDL2_mixer/Mix_PlayChannel) достаточны для параллельных коротких сигналов | Дорожки MIX_Track и отдельные объекты аудиоданных | Для MVP достаточно обеих. При росте числа независимых источников и групп удобнее SDL3. Не передавать номера каналов или указатели дорожек в Python API расширений. |
| asyncio, NVDA и тесты | [SDL_PollEvent](https://wiki.libsdl.org/SDL2/SDL_PollEvent) вызывается в потоке видеоподсистемы | [SDL_PollEvent](https://wiki.libsdl.org/SDL3/SDL_PollEvent) требует главного потока | Оставить видео на главном потоке в обеих пробах. Речь и брайлевские сообщения адресовать отдельным backend. Выбор SDL не решает блокировки при перемещении окна и не заменяет проверку с NVDA. |

Базовые библиотеки SDL, TTF и Mixer обоих поколений используют zlib. PySDL2 заявляет Public Domain/zlib, PySDL3 — MIT. Проверка внешних кодеков, шрифтов и прочих частей сборки обязательна и при принятой для заимствований GPL-3.0-or-later. [sdl2-compat](https://github.com/libsdl-org/sdl2-compat) сохраняет API SDL2 поверх SDL3 и полезен существующим программам. Для Cogiterm добавляет слой совместимости без потребности в старом API. В экспериментах использована классическая SDL2.

### Изолированная проба M0 на Windows 11

Это исторический замер до перехода на Python 3.15.3. Для выбора SDL в M01 повторить пробы на целевом интерпретаторе.

Собственное наблюдение на Windows 11 build 26300, CPython 3.14.7 AMD64. Два независимых каталога, без установки в системный Python. После первой успешной пробы каждой ветки трижды чередовались запуски нового процесса `python -ISB`. Измерялось время от запуска процесса до выхода, включая импорт, инициализацию и очистку. Кэш ОС не сбрасывался.

| Показатель | PySDL2 | PySDL3 |
|---|---:|---:|
| Версии SDL / TTF / Mixer по API | 2.32.10 / 2.24.0 / 2.8.2 | 3.4.22 / 3.2.2 / 3.2.6 |
| Скрытое окно 320×200, dummy video | Успех | Успех |
| «Привет», Arial 18, размер поверхности | 60×21 | 60×21 |
| Два источника PCM с тишиной, dummy audio | Каналы 0 и 1 | Обе дорожки запущены |
| Время трёх процессов, мс | 225, 217, 222 | 701, 698, 710 |
| Медиана, мс | 222 | 701 |
| Файлы проб без .pyc, байт | 12 758 672 | 12 551 402 |
| Из них DLL, байт | 9 175 040 | 6 903 296 |

Для повтора распаковать указанные wheels в отдельные каталоги и добавить только каталог соответствующей пробы в sys.path. Для SDL2 задать SDL_VIDEODRIVER и SDL_AUDIODRIVER в dummy, использовать TTF_RenderUTF8_Blended и Mix_QuickLoad_RAW. Для SDL3 взять DLL из официальных x64 ZIP трёх релизов, задать SDL_VIDEO_DRIVER и SDL_AUDIO_DRIVER в dummy и применить настройки ниже. Использовать TTF_RenderText_Blended и MIX_LoadRawAudio. В обоих случаях формат PCM S16 mono 22050 Гц, 44 100 нулевых байт, затем освобождение ресурсов. Для PySDL3 были установлены requests 2.34.2, packaging 26.4 и aiohttp 3.14.5 с зависимостями. Аудит Python блокировал socket.connect и socket.getaddrinfo в процессе пробы SDL3.

**Ограничения.** PySDL3 выдала предупреждения о версиях. Обёртка ожидала SDL 3.4.16 и Mixer 3.2.4. Проверенные вызовы отработали с более свежими patch-версиями. Проверить остальные используемые функции и зафиксировать проверенную пару перед поставкой. Размер каталогов включает разные наборы вспомогательных DLL и Python-пакетов, исключает сам интерпретатор. Близкий объём этих каталогов не определяет размер итогового ZIP. Разница 479 мс относится ко всей пробе. Она не характеризует рендер большого журнала, задержку клавиш или нагрузку в простое.

Реальное окно, устройство вывода, IME, NVDA, Windows 10 и запуск без сети в чистой VM остаются в [M01](../milestones/m01.md). В production планируется один SDL-адаптер после выбора. Отдельная универсальная обёртка над всеми API двух поколений не требуется.

### Детали кандидата SDL3

| Артефакт | Факты | Выбор и ограничение |
|---|---|---|
| [SDL 3.4.22](https://github.com/libsdl-org/SDL/releases/tag/release-3.4.22) | zlib, релиз 01.12.2026. [SDL_PollEvent](https://wiki.libsdl.org/SDL3/SDL_PollEvent) требует main thread, при системном перемещении окна возможна блокировка | Основной frontend. Начать с ограниченного опроса и отрисовки при изменениях. Измерить нагрузку в простое и паузу при resize. |
| [SDL_ttf 3.2.2](https://github.com/libsdl-org/SDL_ttf/releases/tag/release-3.2.2) | zlib, релиз 31.03.2025. [Текстовый движок renderer](https://wiki.libsdl.org/SDL3_ttf/TTF_CreateRendererTextEngine) привязан к потоку renderer. Есть [резервные шрифты](https://wiki.libsdl.org/SDL3_ttf/TTF_AddFallbackFont) | Основной кандидат для отрисовки строк. Проверить покрытие, shaping, DPI и метрики курсора. Период между релизами длиннее, совместимость с выбранной SDL проверить отдельно. |
| [SDL_mixer 3.2.6](https://github.com/libsdl-org/SDL_mixer/releases/tag/release-3.2.6) | zlib, релиз 30.11.2026. Ветка 3 использует [MIX_Init](https://wiki.libsdl.org/SDL3_mixer/MIX_Init) и [дорожки](https://wiki.libsdl.org/SDL3_mixer/MIX_CreateTrack) | Полезен для нескольких одновременных звуков. Начать с WAV. Если комплект кодеков чрезмерен, сравнить с [SDL_AudioStream](https://wiki.libsdl.org/SDL3/SDL_AudioStream) по размеру и сложности управления воспроизведением. |
| [PySDL3 0.9.12b1](https://pypi.org/project/pysdl3/0.9.12b1/), [список SDL](https://wiki.libsdl.org/SDL3/LanguageBindings) | MIT, beta от 03.09.2026, ctypes, py3-none-any. В wheel есть SDL_ttf.py и SDL_mixer.py с TTF_Init и MIX_Init. Требуются requests, aiohttp и packaging | Первый кандидат из-за полноты охвата. Beta, динамические типы и загрузчик требуют адаптера, проверки сигнатур и фиксации версии. Чистый Python wheel не удостоверяет ABI DLL. |
| [sdl3 0.2.0rc0](https://pypi.org/project/sdl3/0.2.0rc0/), [PySDL2](https://pypi.org/project/PySDL2/0.9.17/) | Первый указывает на тот же проект Aermoss, публикация 02.04.2025. Второй относится к SDL2, public domain/zlib | Не считать sdl3 независимой реализацией и не устанавливать вместе. PySDL2 проверяется отдельно с SDL2. Резерв для SDL3 — узкий слой [ctypes](https://docs.python.org/3.15/library/ctypes.html) над официальными заголовками, с собственными тестами размеров структур, типов, освобождения памяти и callbacks. |

**Обязательная проверка PySDL3.** [Авторы описывают автозагрузку](https://github.com/Aermoss/PySDL3). В `sdl3/__init__.py` исследованного wheel есть запросы к GitHub и PyPI, а отсутствие функций может игнорироваться. До импорта проверить режим `SDL_BINARY_PATH` с абсолютным каталогом поставки, `SDL_DOWNLOAD_BINARIES=0`, `SDL_CHECK_VERSION=0`, `SDL_FIND_BINARIES=0` и `SDL_DOC_GENERATOR=0` и `SDL_DISABLE_METADATA=1`. Проверить экспорт именно используемых функций и отсутствие любых обращений в сеть. Эти параметры сработали в локальной пробе с отдельным каталогом DLL. Если без сети импорт ненадёжен, перейти к узкому ctypes-адаптеру.

## Доступность

| Кандидат | Подтверждено | Оценка |
|---|---|---|
| [NVDA Controller Client](https://github.com/nvaccess/nvda/blob/master/extras/controllerClient/readme.md), [пример Python](https://github.com/nvaccess/nvda/blob/master/extras/controllerClient/examples/example_python.py) | LGPL-2.1 для клиентского API. DLL предоставляет проверку NVDA, речь, отмену и брайлевское сообщение | Предпочтителен для первой проверки с NVDA. Меньше промежуточных драйверов, есть пример ctypes. Не обеспечивает сам по себе дерево доступности или маршрутизацию курсора. |
| [Tolk](https://github.com/dkager/tolk), [LGPLv3](https://github.com/dkager/tolk/blob/master/LICENSE.txt) | Поддерживает разные чтецы, определение возможностей, Speak, Braille, Silence, опциональный SAPI. Непотокобезопасен, часть драйверов использует COM. По [метаданным](https://api.github.com/repos/dkager/tolk) последний push в 2024 | Сравнить на том же корпусе. Полезнее при обязательной поддержке нескольких чтецов. Сериализовать Load → вызовы → Unload на одном потоке. Не применять Output для независимых каналов. Проверить каждую драйверную DLL отдельно. |
| [cytolk 0.1.13](https://pypi.org/project/cytolk/0.1.13/), [accessible-output2 0.17](https://pypi.org/project/accessible-output2/0.17/) | Публикации 2023 и 2022 соответственно. Для cytolk есть ABI-зависимые wheels | Совместимость с 3.15 и комплект лицензий нативных частей не подтверждены. Дополнительные обёртки не включать до проверки. |
| [UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-providersoverview), [SAPI](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/ms723602(v=vs.85)) | Windows API для предоставления доступных элементов и для синтеза речи соответственно | UIA исследовать для системной навигации и диапазонов текста. SAPI — возможный речевой резерв без Брайля, только по настройке пользователя во избежание двойной речи. |

Для NVDA и Tolk зафиксировать версию фактически полученного SDK, разрядность DLL, хеш, лицензию и соответствующие исходники. При поставке динамических библиотек сверить условия замены и уведомлений [LGPL 2.1 §6](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html) и [LGPL 3 §4](https://github.com/dkager/tolk/blob/master/LICENSE.txt). Выбор прямого NVDA для первого теста не исключает Tolk.

## Telnet

Для первого MVP GMCP и MCCP2 опциональны. При выключенных опциях проверить фактический отказ клиента от предложений сервера. Для MCCP задать `compression=False`, для GMCP проверить поведение setup_gmcp и приветствия отдельно.

[Стандартный telnetlib удалён с Python 3.13](https://docs.python.org/3/library/telnetlib.html). Исходная спецификация — [RFC 854](https://www.rfc-editor.org/rfc/rfc854), для устойчивого согласования опций полезен [RFC 1143](https://www.rfc-editor.org/rfc/rfc1143).

- **Основной кандидат** — [telnetlib3 5.0.3](https://pypi.org/project/telnetlib3/5.0.3/) от 17.11.2026, ISC, Python ≥3.9. В METADATA wheel указаны wcwidth и на Windows blessed. В client.py есть setup_gmcp, on_gmcp и отправка приветствия, в stream_writer.py — send_gmcp, обработка SB и EOR, в client_base.py — переключение декомпрессии MCCP2. В составе есть test_mccp.py и test_mud_negotiation.py. [Репозиторий](https://github.com/jquast/telnetlib3) меняется, ориентироваться на wheel. Старые описания ветки 2.x здесь недостаточны.
- В client.py `compression=None` допускает предложение сервера, `True` запрашивает MCCP2 и MCCP3, `False` отклоняет оба. Для первой пробы явно отключить, затем проверить только ожидаемое направление. Наличие внутренних методов не доказывает публичную возможность разделить опции, гарантировать лимиты или сохранить порядок текста относительно GMCP. Условие выбора — [R04–R06](technical-risks.md).
- [asynctelnet 0.2.5](https://pypi.org/project/asynctelnet/0.2.5/) — ISC, публикация 2021, поддержка нужных MUD-опций в актуальном Windows-окружении не подтверждена. [Twisted Conch Telnet](https://docs.twisted.org/en/stable/api/twisted.conch.telnet.html) — зрелый низкоуровневый вариант [MIT](https://github.com/twisted/twisted/blob/trunk/LICENSE), но [интеграция реактора](https://docs.twisted.org/en/stable/api/twisted.internet.asyncioreactor.AsyncioSelectorReactor.html) на Windows требует SelectorEventLoop. Собственный автомат поверх asyncio — последний резерв из-за стоимости переговоров, фрагментации и тестирования.

## Проверки и инструменты разработки

| Инструмент | Факты на дату среза | Практическое применение |
|---|---|---|
| [pytest 9.2.0](https://pypi.org/project/pytest/9.2.0/) | MIT, ≥3.10 | Зрелый базовый runner, параметризация и временные каталоги. |
| [pytest-asyncio 1.5.0](https://pypi.org/project/pytest-asyncio/1.5.0/) | Apache-2.0, ≥3.10 | [Strict mode](https://pytest-asyncio.readthedocs.io/en/stable/concepts.html), отдельный loop на тест, проверка незакрытых задач. |
| [Hypothesis 6.179.0](https://pypi.org/project/hypothesis/6.179.0/) | MPL-2.0, ≥3.11 | Активные релизы. Генерировать разбиения потоков и последовательности переходов. Минимальный контрпример сохранять отдельным фиксированным тестом. |
| [Ruff 0.17.8](https://pypi.org/project/ruff/0.17.8/) | MIT, есть win_amd64 | Использовать check и format --check. Фиксировать версию для стабильности правил. |
| [Pyright](https://github.com/microsoft/pyright), [обёртка 1.1.414](https://pypi.org/project/pyright/1.1.414/) | MIT. [Официальный CLI](https://github.com/microsoft/pyright/blob/main/docs/installation.md) доступен через npm, пакет PyPI поддерживается отдельно | Предпочесть закреплённый CLI в CI. Проверять строго ядро, ограничить Any границами ctypes. Node и тестовые инструменты исключить из ZIP. |

## Portable Windows

1. **Приоритет** — [Windows embeddable CPython](https://docs.python.org/3.15/using/windows.html#the-embeddable-package), каталог и ZIP. В составе нет pip, обычное управление через pip не поддерживается. Явно описать пути через [python315._pth](https://docs.python.org/3.15/library/sys_path_init.html#pth-files). Включить библиотеку, runtime и зависимости на этапе сборки. Проверить importlib.metadata без глобального site.
2. **Сравнение** — [PyInstaller 6.22.3](https://pypi.org/project/pyinstaller/6.22.3/) в режиме onedir, GPL с [исключением для сборок](https://pyinstaller.org/en/stable/license.html), Python ≥3.8 и <3.16. Зрелый сборщик, но [динамические импорты](https://pyinstaller.org/en/stable/when-things-go-wrong.html#listing-hidden-imports) и модули stdlib, нужные только будущим расширениям, придётся проверять отдельно. [cx_Freeze 8.8.0](https://pypi.org/project/cx-Freeze/8.8.0/) под PSF-2.0, ≥3.11 и <3.16 — запасной вариант с аналогичной проверкой. Измерить размер, холодный старт и переносимость второго пути.
3. **Установка расширений, гипотеза** — отдельный шаг подготовки, с [uv pip install --target](https://docs.astral.sh/uv/reference/cli/) в пустой каталог версии. Офлайн-репозиторий wheels, --no-index, --find-links, --only-binary :all:, --require-hashes, явные версия Python и платформа. Разрешить только проверенные закреплённые пакеты, исключить исходники, editable, URL и VCS. Проверить [нюансы uv](https://docs.astral.sh/uv/pip/compatibility/). Если uv не поставляется, распространять уже подготовленный каталог зависимостей. Не запускать установку во время обработки события.
4. **Активация** — проверить пересечения импортируемых имён с ядром и другими пакетами, протестировать импорт отдельным запуском того же runtime, сохранить предыдущий комплект, переключить манифест при перезапуске. [Теги wheels](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/) проверять для целевого интерпретатора. Разные каталоги в одном процессе не изолируют sys.modules.
5. **Поставка** — перечень версий, источников, SHA-256, лицензий, исходных архивов и notices для Python, DLL, транзитивных зависимостей, шрифтов и кодеков. Проверить [поиск DLL в Windows](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order) и [os.add_dll_directory](https://docs.python.org/3.15/library/os.html#os.add_dll_directory). Лицензия SDL не покрывает автоматически сторонние компоненты.

### Идентификация просмотренных wheel

SHA-256 локально прочитанных архивов. Сверять с публикацией при повторении. Это не lock и не свидетельство запуска.

| Пакет | SHA-256 |
|---|---|
| [lyntinv 5.0.1](https://pypi.org/pypi/lyntinv/5.0.1/json) | `14b5c40040fe7a13b8d7c0aa93cdc69e05f3a504f7ee32c752fb311143cb7bfc` |
| [PySDL2 0.9.17](https://pypi.org/pypi/pysdl2/0.9.17/json) | `fe923dbf5c7b27bbc1eb2bf58abfa793f8f13fd7ae8b27b1bc2de49920bcbd41` |
| [pysdl2-dll 2.32.10 win_amd64](https://pypi.org/pypi/pysdl2-dll/2.32.10/json) | `65eba83d68c33b22aa5eca6c9a8521cff5044435ecd5b49521068df82674de6a` |
| [pysdl3 0.9.12b1](https://pypi.org/pypi/pysdl3/0.9.12b1/json) | `4ddced58f07bb2c80d657c718c5a70f1b792580fccbc3efbbcdaeee26ffe77f7` |
| [telnetlib3 5.0.3](https://pypi.org/pypi/telnetlib3/5.0.3/json) | `e9a79de5c1b51145c080f566c5eca9dce1c8826595e1ef09b5569635376bd614` |
