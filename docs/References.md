# Источники и сравнение захватов

| Решение | Привод и пальцы | Как подстраивается и регулируется |
|---|---|---|
| MORPHIS | Один линейный привод и три двухзвенных пальца | Два коромысла допускают разные перемещения тросов. Суммарную силу измеряет тензодатчик. |
| Параллельный двухгубочный захват | Две губки, общий механизм смыкания в принятом примере | Заданная траектория. Контакт зависит от формы губок и накладок. |
| [Robotiq 2F-85](https://assets.robotiq.com/website-assets/support_documents/document/2F-85_2F-140_TM_InstructionManual_20210623.pdf) | Два пальца по две фаланги; шарниров больше, чем моторов | Подстройка формы фаланг и настраиваемые параметры смыкания. |
| [Robotiq 3-Finger](https://s3.amazonaws.com/com-robotiq-website-prod-assets/website-assets/support_documents/document/3-Finger_PDF_20210617.pdf) | Три шарнирных пальца и механизм смены конфигурации | Четыре режима, настраиваемое усилие и скорость. |
| [Yale OpenHand Model T](https://www.eng.yale.edu/grablab/openhand/model_t.html) | Один привод и четыре гибких пальца | Шкивный дифференциал. Свободные пальцы продолжают движение до контакта. |
| [OnRobot 3FG15](https://onrobot.com/en/products/3fg15-finger-gripper) | Три пальца с центрирующим смыканием | Внутренний и внешний охват, регулируемая сила. |
| [Festo DHAS](https://media.festo.com/media/204225_documentation.pdf) | Гибкие накладные пальцы Fin Ray | Фаланги образованы гибкими стенками и рёбрами. Привод и сила зависят от захвата, на котором установлены пальцы. |

Сравнение касается архитектуры. Модели различаются назначением, силовыми диапазонами и уровнем готовности. Для сопоставления ресурса или эффективности нужны испытания в одинаковых режимах.

- Ma R. R., Odhner L. U., Dollar A. M. *A Modular, Open-Source 3D Printed Underactuated Hand*. ICRA, 2013. Публикация указана в документации [Yale OpenHand](https://www.eng.yale.edu/grablab/openhand/model_t.html).
- [Паспорт Actuonix L16](https://www.actuonix.com/assets/images/datasheets/ActuonixL16datasheet.pdf).
- [Расчётная база и CAD-аудит](Validation.md).
