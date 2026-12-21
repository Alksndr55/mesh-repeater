# Mesh Repeater v1.37

Designed by @Alksndritm. Одноплатное исполнение MAIN и ведущая разводка общего проекта.

[Открыть проект KiCad](design/MeshRepeater_v1/MeshRepeater_v1.kicad_pro) · [Плата](design/MeshRepeater_v1/MeshRepeater_v1.kicad_pcb) · [Схема](design/MeshRepeater_v1/MeshRepeater_v1.kicad_sch) · [PDF общей схемы](output/current/shared_schematic.pdf).

[BOM](bom/COMPONENT_BOM.csv) · [Сборка](docs/ASSEMBLY_RU.md) · [Общая электрическая часть](../docs/ASSEMBLY_COMMON_RU.md) · [LC-фильтр](../docs/LC_FILTER_RU.md) · [Расчёт LiFePO₄ 1S](../docs/LIFEPO4_1S_RU.md) · [Порядок выпуска](../docs/WORKFLOW_RU.md) · [Лицензия](LICENSE.md).

Нативные файлы KiCad и проверенные экспорты находятся в `design/` и `output/current/`. [Инструкция R02](docs/Mesh_Repeater_v1.37_Assembly_R02.pdf) включает обновлённые схемы. После распаковки архива NexusBV запускается через `START_NaIon_COLD.cmd` или `START_LTO_2S.cmd`; отдельного `Start.cmd` нет. Профиль LiFePO₄ 1S пока является только расчётом. Новый LC-фильтр включён в эту ревизию, но ещё не испытан на собранной плате.

На плате установлен watchdog v1.00. [Исходники и порядок программирования](design/watchdog_reference/INTEGRATION_RU.txt). Разводка описана в [правилах](../docs/ROUTING_RULES_RU.md) и [отчёте](../docs/ROUTING_RESULT_RU.md).
