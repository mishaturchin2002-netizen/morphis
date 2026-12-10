# Проверки и исходные данные

| Проверка | Версия / охват | Источник |
|---|---|---|
| Проверка финальных форм FreeCAD | 189 компонентов, ни одной невалидной формы | [audit_static.json](../engineering/audit_static.json) |
| Импорт STEP | 231 твёрдое тело | [audit_static.json](../engineering/audit_static.json) |
| Снятие кожуха | 20 дискретных положений, список замечаний пуст | [audit_static.json](../engineering/audit_static.json) |
| Сценарии Blender | Пять предметных сцен по 77 проверенных поз | [scene_audit.json](../engineering/scene_audit.json) |
| Квазистатическая сила и кинематика | FINAL_RELEASE, сохранённые контакты и тросовые ветви | [trajectory.csv](../engineering/trajectory.csv), [holding_sensitivity.csv](../engineering/holding_sensitivity.csv) |
| Сходство CAD | 182 из 189 BRep совпадают с V1.1 COMPACT | [design.json](../engineering/design.json) |

Цифровая проверка снятия кожуха выполнялась без предметов. Выборочная проверка анимации описывает геометрию в контрольных кадрах. Ролики прежнего корпуса показывают постановочный перенос. Ресурс, давление, коэффициент трения и пиковую нагрузку требуется измерить на образце.
