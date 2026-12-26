# M01.6 · Расширения и экспериментальная поставка

[План E и F](../../docs/milestones/m01.md) · [Наблюдения](../../docs/research/m016-portable.md) · [Проверки](../../tests/test_portable_fixture.py)

## Подготовка на машине сборки

Windows 11 x86-64, CPython 3.15.3, uv 0.14.0. Сначала выполните [подготовку проекта](../../README.md#подготовка-в-powershell), [SDL](../sdl/README.md#подготовка) и [NVDA Controller Client](../accessibility/README.md#подготовка-windows-11-x86-64). Работайте в новой сессии PowerShell из корня проекта. Используйте чистые каталоги зависимостей. В ZIP попадут файлы из artifacts/telnet, .tools/m012/2, .tools/m012/3, .tools/m012/dll3 и .tools/m013/nvda. Не кладите туда пользовательские файлы.

```powershell
$python = "$PWD\.venv\Scripts\python.exe"
uv pip install --target artifacts/telnet --require-hashes --only-binary :all: -r experiments/telnet/telnet.txt
uv pip install --target artifacts/m016/build --require-hashes -r experiments/portable/build.txt
& $python -m experiments.portable.prepare
```

[Подготовка](prepare.py) скачивает встраиваемый CPython и два Windows wheel orjson, сверяет SHA-256 и собирает локальный [пакет](addon/pyproject.toml) через встроенный backend uv. Исходники пакета влияют на закреплённый хеш wheel. При намеренном изменении проверьте содержимое пересобранного архива и обновите ADDON. При изменении инструментов обновите фиксацию командой `uv pip compile experiments/portable/build.in --generate-hashes -o experiments/portable/build.txt`.

## E · Офлайн-установка и перезапуск

```powershell
& $python -m pytest -q tests/test_portable_fixture.py
& $python -m experiments.portable.install --output artifacts/m016/release
```

Укажите новый выходной каталог. [Установщик](install.py) использует только заранее выбранные версии и хеши, локальный набор wheel, пустой target и uv с отключёнными индексом, сетью, кэшем и загрузкой Python. После проверки имён верхнего уровня модуль host в новом процессе загружает .pyd, проверяет его путь и версию, выполняет сериализацию и пробы расширений. Успешная проверка разрешает атомарную замену active.txt. Оба комплекта сохраняются. Результат находится в release/install.json.

Проверьте последовательность 3.12.0 → 3.13.0 → 3.12.0 → 3.13.0. В отказах проверяются неверный хеш, конфликт версий, несовместимый тег, файл на месте каталога и манифест только для чтения. Файл с переименованным тегом создаётся во временной копии. Старый комплект проходит повторный импорт после каждого отказа.

[Скрипт](script.py) и пакет с entry point cogiterm.probe используют один [реестр](lifecycle.py). Проба рассчитана на доверенный однофайловый модуль и одноуровневый пакет. Расширения имеют права процесса. Для каждого из 50 циклов ожидаются одна команда, одно уведомление и один таймер. Из 50 задач 17 успевают выдать эффект, 17 завершаются после отзыва владельца, 16 отменяются. Ошибки импорта, частичной активации и остановки проверяются на временных копиях в pytest.

## F · Сборка и сравнение

```powershell
& $python -m experiments.portable.bundle artifacts/m016/release/sets artifacts/m016/b1
$env:PYTHONPATH = "$PWD\artifacts\m016\build"
foreach ($name in 'probe','fixed') {
    $extra = @()
    if ($name -eq 'fixed') { $extra = @('--hidden-import','mailbox') }
    & $python -m PyInstaller --onedir --noupx --log-level WARN --workpath artifacts/m016/work --distpath artifacts/m016/dist --specpath artifacts/m016 --name $name @extra experiments/portable/external.py
    if ($LASTEXITCODE) { throw $name }
}
& $python -m experiments.portable.verify artifacts/m016/b1/Cogiterm-M01.zip "artifacts/m016/Стенд 2" --frozen artifacts/m016/dist
& $python -m experiments.portable.inventory "artifacts/m016/Стенд 2/Когитерм после переноса" | Set-Content -Encoding ascii artifacts/m016/inventory.json
```

Для повторов выбирайте новые каталоги сборки и стенда. Используйте только собственные архивы. [Проверка](verify.py) распаковывает ZIP, проверяет sha256.json, запускает A, C, D и E до и после перемещения, временно убирает SDL3_ttf.dll и восстанавливает её. Для сравнения копирует наборы рядом с двумя тестовыми EXE. В report.json сохраняются результаты ZIP, в comparison.json — десять замеров каждого варианта. Без --frozen сравнение с onedir пропускается. Инструменты сборки, uv и wheel для переустановки в ZIP не входят.

## Повтор без Python в чистой VM

1. Подготовьте чистую Windows 11 x86-64 с обычной учётной записью, без установленного Python. Перенесите только ZIP. Отключите внешний сетевой адаптер, оставьте loopback. Сверьте SHA-256 своей сборки на обеих машинах. Запишите сборку Windows, CPU, дисплей, DPI и аудиоустройство.
2. Распакуйте в доступную для записи папку с кириллицей и пробелами. Откройте PowerShell в **другой** доступной для записи папке. Укажите абсолютный путь к распакованному каталогу. Выполните блок и сохраните вывод.

```powershell
$root = 'C:\Пробы клиента\Cogiterm'
$exe = Join-Path $root 'python.exe'
foreach ($n in 2,3) {
    & $exe -B -m experiments.portable.launch A $n hidden --output "logs/A$n.json"
    if ($LASTEXITCODE) { throw "A$n" }
    & $exe -B -m experiments.portable.launch D $n split --quick --output "logs/D$n.json"
    if ($LASTEXITCODE) { throw "D$n" }
}
& $exe -B -m experiments.portable.launch C replay
& $exe -B -m experiments.portable.launch C loopback
& $exe -B -m experiments.portable.launch E
& $exe -B (Join-Path $root 'external.py')
```

3. Переместите весь каталог, измените $root, выберите другую папку журналов и повторите блок. Ожидаются два успешных запуска A и D, по 15 примеров C в каждом режиме, по 50 циклов E для обеих форм и вывод entry sample, stdlib mailbox. Для полной нагрузки D уберите --quick. Путь интерпретатора и модулей определяется относительно ZIP. Данные Telnet синтетические и открытые.
4. На физическом стенде с NVDA повторите проверку B из перемещённой копии. Команда `& $exe -B -m experiments.portable.launch B detect --count 10 --output logs/nvda.json` не включает вывод. В отдельном пользовательском сеансе с согласия участника повторите по одному вызову speech и braille без --count с разными именами журналов. Сверьте [ожидаемые сообщения](../accessibility/README.md#пробы-без-окна) с тем, что действительно услышал и прочитал участник.
