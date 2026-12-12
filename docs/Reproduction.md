# Воспроизведение расчётов и материалов

## Графики и контрольные значения

Запустите из корня репозитория `python scripts/blueprint_charts.py`. Скрипт на стандартной библиотеке читает CSV и JSON из `engineering/` и обновляет SVG с тёмным и белым фоном в `public/blueprint/charts/`.

Проверьте в `holding_sensitivity.csv` строки `Bottle,152` при μ = 0,80 и η = 0,70 или 0,80. Эталонные значения `hold_N` — 7,7735 и 9,3494 Н. Отметки раннего контакта с мячом хранятся в `release_calculation.json`.

## Численная модель

Контактная модель R1 и расчёт FINAL_RELEASE находятся в [scripts/calculation](../scripts/calculation). Для запуска решателя требуется Python с NumPy, SciPy и модулями FreeCAD и Part. Сценарий повторного расчёта бутылки читает исходный массив траекторий и пишет результаты в указанную выходную папку. Сверяйте выходную таблицу с опубликованной с учётом округления, поскольку версии численных библиотек могут слегка изменять сходимость.

```sh
python scripts/calculation/recompute.py --output verification-output
```

## CAD и 3D

FreeCAD 1.1 открывает финальный FCStd и STEP напрямую. Blender 4.5.3 открывает готовый BLEND. Скрипты `docs/morphis_cad.py` и `docs/morphis_blender.py` документируют сборку в исходной рабочей среде. Для реконструкции от исходников они используют историческую проектную раскладку и входные CAD, а публичные файлы позволяют использовать готовую сборку.

Для экспорта GLB из существующей сцены см. [export_models.py](../scripts/export_models.py). Для проверки готовых GLB нужны Python и Node.js 22.15+. Запустите `python scripts/check_assets.py` и `node scripts/check_runtime.mjs`.

Обновление графической обложки и проекций через `scripts/blueprint_assets.py` использует внутренние исходные PNG и сетку MORPHIS_FINAL из рабочей папки. Готовые оптимизированные изображения входят в репозиторий.

## Публикация PDF

Положите утверждённый PDF и кадры слайдов в `public/presentation/`. Укажите пути `./public/presentation/...` в полях `pdf` и `slides` файла `public/presentation.json`. При пустом списке сайт показывает статус подготовки.

Для получения новых изображений атласа в рабочем каталоге с финальной сеткой выполните `python scripts/atlas_hd.py --source ПУТЬ_К_MORPHIS_FINAL`. Требуются NumPy и Pillow. Скрипт использует `REPORTS/morphis_meshes.json.gz` и экспортирует WebP и белые PNG. Веб-сайт не требует Python после запуска статического сервера.
