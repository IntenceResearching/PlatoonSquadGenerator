# Исследованные пользовательские игровые логи

Оригиналы в `/tmp/arena-coding-uploads/` на момент создания; в репозиторий не
публиковались. Хэши позволяют проверить повторно полученный файл.

| Файл | SHA-256 | Ключевое наблюдение |
|---|---|---|
| game_28279094.log | 65587bd51ab539edee9bd3bd71d409732fe16334d4437a4727535f08a0991378 | См. V84-LOG-28279094.md. |
| game_28280562.log | fff2dfa53aa8972812e0f759525456ec3ee7a723e51cc7dfa237cce3d6b2e462 | v85, root `id_type` = string; см. V86-STRING-ENTITY-ID.md. |
| game_28280595.log | e9fc67a9b8256e0ae0609a1e544bd8468372de522f857607e40dd7fc034575bf | v86, 5/20, подход и `unknown_result`; см. V86-LOG-28280595.md. |
| game_28280911.log | 98b056f7bda18614effb4dedbbf263fc7890240732ecf7f2b2967d99e8bc55f8 | v87 `runtime.lua(2356): too many upvalues (limit=32)`; общий SimCallbacks не импортируется, OnPlayerQuery 120 и OnCameraFinish 1 ошибок. |
| game_28280916.log | ed8aee90e3bdcc10699607d4c7944f46bef5771a25634b68e336b9c22dfef12d | Та же ошибка v87; OnPlayerQuery 34 и OnCameraFinish 1 ошибок. |

В обоих v87 логах повреждается импорт общего `SimCallbacks.lua` после отказа
runtime; это может нарушить начальные события игры. Игрок сообщил об отсутствии
командира; точная цепочка спавна по этим строкам не доказана. Исходник hook
импортирует runtime на верхнем уровне. Иные последствия целиком не установлены.
