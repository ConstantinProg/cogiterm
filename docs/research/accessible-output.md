# Проверка Accessible Output для Cogiterm

26.12.2026 · Windows 11 x86-64 · CPython 3.15.3 · NVDA 2026.3.3

**Идентификация.** По запросу accessabilityOutput не найдено точного названия в [PyPI](https://pypi.org/pypi/accessabilityOutput/json) и [поиске GitHub](https://api.github.com/search/repositories?q=accessabilityOutput). Вариант accessability-output в PyPI тоже вернул 404. Рассмотрено семейство Accessible Output. Соответствие исходному названию предположительное.

| Кандидат | Проверено |
|---|---|
| [accessible-output 0.7.5](https://pypi.org/project/accessible-output/0.7.5/) | Публикация 2011 года, среди файлов есть Python 2.7 egg и win32 installer. Запуск не проверялся. |
| [accessible-output2 0.17](https://pypi.org/project/accessible-output2/0.17/) | Публикация 09.07.2022. Описание указывает MIT для обёртки. Есть wheel и отдельные методы вывода. Проверены импорт и обнаружение NVDA. |
| [accessible-output3 0.1.2](https://pypi.org/project/accessible-output3/0.1.2/) | Публикация 16.03.2023, на PyPI только исходный архив. В доступном outputs/nvda.py вызовы речи и Брайля также не передают коды ошибок клиенту. Статическая проверка без установки. |

## Что проверено на версии 0.17

1. Установили в изолированный каталог через uv pip install --target с --only-binary :all:. Вместе с пакетом разрешились libloader 1.4.3, platform-utils 1.6.3, platformdirs 4.16.0 и pywin32 312. В lock-файл проекта они не добавлены.
2. Использовали явно accessible_output2.outputs.nvda.NVDA. Метод is_active вернул True в пользовательском сеансе и False в песочнице. Реальную речь, Брайль и отмену через эту обёртку не вызывали.
3. Подменили объект lib в экземпляре NVDA тестовым объектом с кодом возврата 1722 для всех функций. Получили False для is_active и None для speak, braille и silence. Это соответствует [исходникам адаптера](https://github.com/AccessibleApps/accessible_output2/blob/449a7ee850749dbbb55a73830909b5089329826a/accessible_output2/outputs/nvda.py). Без дополнительной обвязки нельзя отличить успешный вывод от ошибки RPC по результату этих методов.
4. Обнаружили восемь DLL в каталоге lib пакета, включая библиотеки других чтецов. SHA-256 встроенного nvdaControllerClient64.dll — `41c1f5df5997e798fcfbf7c8f2589de811e768b069a60710600cf57cb23a0b09`. Он отличается от SHA-256 проверенной [DLL NV Access](../../experiments/accessibility/prepare.py). Различие хешей само по себе не свидетельствует о дефекте.

## Решение

В MVP использовать только [NVDA Controller Client](https://github.com/nvaccess/nvda/blob/release-2026.3.3/extras/controllerClient/readme.md) через [ScreenReaderService](../../experiments/accessibility/service.py). Он сохраняет собственную диагностику каждого канала и позволяет подставить другой адаптер после MVP. Преимущество Accessible Output в автоматическом выборе чтеца сейчас не требуется. Включение обёртки потребовало бы проверки новых зависимостей, состава DLL и восстановления потерянных кодов ошибок.
