# Cogiterm

Программируемая терминальная среда для текстовых MUD. Цель MVP — Telnet, управление с клавиатуры, речь и брайлевские сообщения на Windows 11 x86-64.

В M01.2 доступны [пробы SDL2 и SDL3](experiments/sdl/README.md) и [результаты на Windows 11](docs/research/m012-sdl.md). Запускаемого клиента пока нет. [Дорожная карта](docs/roadmap.md) · [План прототипа](docs/milestones/m01.md) · [Исследовательские пробы](experiments/README.md) · [Архитектура](docs/architecture/decisions.md)

В M01.3 добавлены [пробы сервиса NVDA](experiments/accessibility/README.md). [Проверены речь и сообщения на Bluetooth-дисплее](docs/research/m013-accessibility.md).

В M01.4 добавлена [проба Telnet](experiments/telnet/README.md). [Проверены фрагментация потока и обмен через loopback](docs/research/m014-telnet.md).

В M01.5 [сравниваются два способа запуска SDL и asyncio](experiments/loop/README.md). [Измерения и выводы](docs/research/m015-loop.md).

В M01.6 доступны [пробы расширений и сборки ZIP](experiments/portable/README.md). [Сравнение поставок и статус рисков M01](docs/research/m016-portable.md).

## Подготовка в PowerShell

Для разработки используем CPython 3.15.3 x64. Нужны [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.14.0 и Node.js 24 с npm для официального Pyright. Если uv уже распакован в локальную папку .tools, добавьте её в PATH текущей сессии командой `$env:Path = "$PWD\.tools;$env:Path"`.

```powershell
uv python install 3.15.3
uv sync --locked
npm.cmd ci --ignore-scripts
```

## Проверки

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
npm.cmd run typecheck
uv run --locked python -m pytest -q
```

Тесты проверяют интерпретатор, асинхронный callback, UTF-8 и редактирование графем на генерируемых примерах. Они работают без окна, SDL, NVDA и сетевого сервера. Для зависимостей используйте uv.lock и package-lock.json. Node.js нужен только при разработке.

[GitHub Actions](.github/workflows/ci.yml) повторяет проверки на Windows x64 с версией CPython из [.python-version](.python-version). Ruff и Pyright настроены на Python 3.15. Облачный runner не заменяет проверку на Windows 11 и физических устройствах.

Условия заимствования кода и происхождение Lyntin описаны в [исследовании](docs/research/lyntin.md). Исходники Lyntin в поставку этого этапа не входят.
