# Lyntin и границы заимствования

M0 · 26 декабря 2026 · [Стек](technology-stack.md) · [Решения](../architecture/decisions.md)

**Вывод.** Основной образец поведения — предоставленная [версия 4.2](https://sourceforge.net/projects/lyntin/files/). Сравнивать стоит отдельные функции и сценарии. Запуск старого движка внутри Cogiterm потребует одновременно переносить модель потоков, глобальное состояние и синтаксис Python 2. Совместимость команд не требуется.

## Происхождение и форки. Подтверждённые сведения

- Историческая точка входа — [проект SourceForge](https://sourceforge.net/projects/lyntin/), [архив выпусков](https://sourceforge.net/projects/lyntin/files/) и CVS под корнем `/cvsroot/lyntin`. [Письмо сопровождающего](https://sourceforge.net/p/lyntin/mailman/message/5898674/) объясняет разделение поколений. Доступность живого checkout CVS не подтверждена.
- [lyntin-classic](https://github.com/lyntin/lyntin-classic), [lyntinng](https://github.com/lyntin/lyntinng) и [lyntin/lyntin](https://github.com/lyntin/lyntin/tree/fe31fb8d323b1c578249dc59bcb0d11d101dd79a) представляют поколения 1–2, 3 и последующую ветку. Также найден [монорепозиторий f33rx](https://github.com/f33rx/lyntin-monorepo). По [поиску GitHub](https://api.github.com/search/repositories?q=lyntin+fork:true) у этих репозиториев были push в августе 2026. Дата импорта истории сама по себе не подтверждает поддержку.
- [sochotnicky/lyntin](https://github.com/sochotnicky/lyntin/tree/54d5c648105517a3eeec1707b0fbc4b08a7bc566) описан как конверсия Bazaar. Это ближайший проверенный источник для ссылок на 4.2. Ещё одна [копия rascul](https://github.com/rascul/lyntin-source) датируется 2014 годом. [servusdei2018](https://github.com/servusdei2018/lyntin/tree/dc1b7d516025e0477b9ce59b99a76e592e3a61d6) с последним push в 2020 сохраняет несовместимый синтаксис.
- [Lyntin V 5.0.1](https://pypi.org/project/lyntinv/5.0.1/) от 12.03.2025 прямо заявляет форк 4.2 для Python 3, требует Python ≥3.7 и указывает [GitLab](https://gitlab.little-beak.com/drexl/portlyntintopython3). Проверен wheel с PyPI, состояние GitLab не установлено. В `lyntin/net.py` после `recv(1024)` данные декодируются как Latin-1. Порт полезен для сверки миграции, пригодность для UTF-8 MUD требует отдельного теста.
- [guchengzhong](https://github.com/guchengzhong/lyntin) описывает диктовку и Tauri, совпадение имени исключено. Поиск по имени, архивам и PyPI не исчерпывает переименованные и частные форки. Поддерживаемую ветку с проверенной совместимостью 3.14 и Windows установить не удалось.

## Лицензия

Карточка SourceForge помечена GPLv2. В локальных [LICENSE](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/LICENSE) и [COPYING](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/COPYING) приведён текст GNU GPL 3, в PKG-INFO указана GPLv3. Заголовки [engine.py](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/engine.py), [utils.py](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/utils.py) и [action.py](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/action.py) явно допускают версию 3 или более позднюю. Та же формулировка есть в engine.py пакета V. **Для этих файлов ориентир GPL-3.0-or-later.** Не все файлы имеют такую шапку, в частности тестовые данные, UI и упаковочные скрипты требуют собственной проверки.

**Практическая рекомендация по [§§ 2, 4–6, 10, 14 GPLv3](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/COPYING)**. Внутреннее исследование не требует публикации. До переноса фиксировать источник, ревизию, путь, авторские уведомления и лицензию. При распространении производной программы сохранить уведомления и текст лицензии, отметить изменения и даты, лицензировать целое на применимых условиях GPL, обеспечить получателям соответствующий исходный код со скриптами сборки и установки по §6. Для загрузки ZIP проще предложить рядом исходный архив той же сборки. Проверить совместимость DLL и условия распространения связанных плагинов отдельно. Граница Python API сама по себе не решает вопрос производности.

**Согласовано владельцем проекта** — при заимствовании кода Lyntin для Cogiterm принимается GPL-3.0-or-later. Проверка происхождения и совместимости каждого фактически переносимого файла сохраняется.

## Проверка на CPython 3.14.7 под Windows

Собственный статический эксперимент. Для каждого `*.py` рекурсивно выполнен `ast.parse(path.read_bytes())`, подсчитаны SyntaxError. Для ZIP и wheel применён тот же вызов к байтам записей. Считались все файлы, включая инструменты, поэтому доли между разными деревьями напрямую несопоставимы. Код пакетов не исполнялся.

| Срез | Файлов | Ошибок синтаксиса |
|---|---:|---:|
| Локальный 4.2 | 47 | 12 |
| sochotnicky 54d5c64 | 72 | 21 |
| lyntin/lyntin fe31fb8 | 72 | 21 |
| servusdei2018 dc1b7d5 | 39 | 9 |
| lyntinv 5.0.1 | 46 | 0 |

При побайтовой сверке по относительному пути 46 из 47 локальных Python-файлов совпали с 54d5c64, `tools/__init__.py` там отсутствует. Для fe31fb8 совпали только четыре. Это не оценка семантического сходства. Воспроизведение локального замера из корня проекта в PowerShell

```powershell
@'
import ast, pathlib
paths = list(pathlib.Path("lyntin-4.2").rglob("*.py"))
errors = []
for path in paths:
    try:
        ast.parse(path.read_bytes())
    except SyntaxError as exc:
        errors.append((str(path), exc.lineno))
print(len(paths), len(errors), errors)
'@ | python -
```

[INSTALL](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/INSTALL) упоминает Python 2.2/2.3 и Tkinter. [setup.py](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/setup.py) использует distutils, ez_setup и setuptools, оставляет install_requires пустым с FIXME. Например, `alias.py:64` использует старый raise. Даже после исправления грамматики останутся Queue, thread, ConfigParser, has_key, относительные импорты и граница bytes/str. [distutils удалён из стандартной библиотеки](https://docs.python.org/3/library/distutils.html). Ноль ошибок AST не гарантирует импорт или работу.

## Как устроен 4.2. Наблюдения по коду

| Узел | Механика и последствия |
|---|---|
| [Engine](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/engine.py), [Event](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/event.py), [exported](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/exported.py) | Singleton владеет очередью Queue, UI, менеджерами, сессиями и реестром потоков. InputEvent, MudEvent, OutputEvent и SpamEvent исполняют execute. Именованные hooks хранят функции с приоритетами. Уведомления и последовательные преобразования данных различаются, но контракты передаются словарями. |
| [Сеть](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/net.py) | SocketCommunicator опрашивает сокет в цикле, читает по 1024 байта, разбирает IAC, ECHO, TERMTYPE, EOR и GA, экранирует IAC при записи. Есть эвристика prompt. В write используется send, для которого [возможна частичная запись](https://docs.python.org/3/library/socket.html#socket.socket.send). Обработчиков GMCP и MCCP2 в этом модуле не обнаружено. |
| [Session](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/session.py) | Engine хранит именованные сессии, текущую и специальную common. Session связывает коммуникатор, переменные, буфер данных и prompt. handleMudData задерживает хвост ESC без m, затем применяет splitlines(1) и mud_filter_hook с data/dataadj. Возврат None подавляет фрагмент. Разрез TCP может изменить границу совпадения. |
| [Команды](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/commandmanager.py), [аргументы](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/argparser.py) | Engine до передачи сессии обрабатывает историю, повторы, адресацию по имени и #all. CommandManager хранит функцию, имя и парсер. Модули публикуют commands_dict через [modutils](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/modutils.py). Часть маршрутизации обходит общий реестр. |
| [Алиасы](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/alias.py), [действия](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/action.py) | Алиас раскрывается в user_filter_hook с приоритетом 20. Прямое самораскрытие запрещено. Action в mud_filter_hook с приоритетом 75 ищет regex по цветному или очищенному тексту, учитывает приоритет, одноразовость и tag, перекомпилирует выражения при изменении переменных. |
| [Планировщик](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/scheduler.py) | runtimer движка посылает timer_hook. Различаются относительные тики и реальное время, есть повтор и привязка команды к сессии. При переносе потребуется явная политика пропущенных тиков. |
| [Загрузка](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/__init__.py), [advanced](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/advanced.py) | Динамический импорт, sys.modules, load/unload, ручное снятие регистраций. Конкретный дефект в alias.py:356–357 — unload вызывает hook_register дважды вместо снятия подписок. Реальные последствия зависят от состояния очереди. |
| [Конфигурация](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/config.py) | ConfigManager поддерживает типы string, char, int, bool. В engine.py:972–1077 последующие INI перекрывают ранние, .lyntinrc ставится первым в список командных файлов, модули сохраняют состояние через write_hook. Данные и исполняемые команды пересекаются. |
| [Тесты](https://github.com/sochotnicky/lyntin/tree/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/modules/testsystem), [инструменты](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/tools/README) | Шесть пар test/benchmark для alias, config, gag, speedwalk, tintin и variable, модуль testmodule, утилиты lyntinunittest и тестовый MUD Neil’s Pub. Это материал для сценариев. Тесты не запускались, покрытие сети и доступности ими не подтверждено. |

## Предлагаемая классификация

Категория относится к указанной части компонента. Для Reuse и Adapt с переносом кода вести журнал происхождения.

| Категория | Что взять | Обоснование и проверка |
|---|---|---|
| Reuse | Пара CHOMP_EOL и chomp из [utils.py:142–155](https://github.com/sochotnicky/lyntin/blob/54d5c648105517a3eeec1707b0fbc4b08a7bc566/lyntin/utils.py) для завершённых командных строк | Изолированная зависимость от re. Проверить пустую строку, CRLF, несколько окончаний и внутренний LF. Не применять к потоку, где потеряются пустые строки. Отказаться, если достаточно str.rstrip. |
| Adapt | Разбор скобок strip_braces/split_commands, описания команд, семантика action, alias и gag | Сохранить полезные правила после тестов вложенности, экранирования и приоритета. Убрать глобальные настройки и генерацию исполняемого текста из ответов сервера. |
| Adapt | Сценарии testsystem и Neil’s Pub | Выделить входы и ожидаемые эффекты для pytest, заменить часы и сокеты контролируемыми источниками. Точные файлы переносить только после проверки прав. |
| Rewrite | Engine, Event, Session, менеджеры, exported, scheduler, регистрация команд, жизненный цикл модулей | Нужны один владелец, три области, отмена, async и явный адресат вместо singleton и ручной очистки. |
| Rewrite | ANSI, накопление строк, история, вывод и диагностика | Инкрементальные состояния, графемы и доступная навигация требуют иной модели. |
| Replace | net, Queue/потоки ввода-вывода, INI-загрузчик, setup | Проверить telnetlib3, asyncio, TOML и uv по [плану M01](../milestones/m01.md). |
| Discard | Tk/curses/text UI как реализации, ez_setup, обязательная эмуляция Tintin, служебная common как фиктивное соединение | Устаревшие платформенные зависимости и особые случаи без требования совместимости. Полезные общие настройки переходят в Application/Profile. |

Код не перенесён. Первая проверка ценности заимствования — сопоставить стоимость адаптации одного чистого фрагмента с собственной реализацией и записать результат даже при отказе от переноса.
