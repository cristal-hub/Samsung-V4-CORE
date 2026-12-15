# HE-P16 R1.2 — PROTECTED SHA BASELINE RECONCILIATION (FIX-05)

**Замечание (задание §3 FIX-05):** в предыдущих материалах фигурируют разные количества защищённых файлов (26 и 28); происхождение эталонов требует прозрачного подтверждения; если происхождение какого-либо эталона не доказуемо — явно обозначить custody gap.

**Дата:** 2026-12-15. Метод: независимая сверка по фактическим источникам; НИ ОДИН hash не переписывался вручную; НОВЫЙ baseline не создавался копированием текущего состояния; protected scope не изменялся; неопределённость сохранена в отчёте.

---

## 1. Контрольные точки сверки

| Точка | Источник | Состав | Происхождение |
|---|---|---|---|
| A | `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt` (in-repo, принятый аудит F1 Correction 01/02) | 26 файлов | единственный baseline, происхождение которого закреплено in-repo и принят владельцем (HEAD a747ab68; повторно C02 237f82df — 26/26) |
| C | `HE_P16_R1_SHA256_MANIFEST.txt` §2 (in-repo, поставка R1, коммит 654796da, загружен владельцем) | 28 файлов | 26 + 2 F1-owned; состав зафиксирован поставкой R1 |
| D | Дерево коммита `654796daab5bdfe850568863944b06957d75f703` (`git show`) | 28 файлов | независимо от C: содержимое коммита, а не текст манифеста |
| W | Текущее рабочее дерево R1.2 (фактические файлы) | 28 файлов | сверка ДО и ПОСЛЕ всех изменений R1.2 |

Соотношение составов: 26 (A) — строгое подмножество 28 (C/D/W); добавлены только 2 F1-owned файла: `historical_engine/carrier_integration.py` и `historical_engine/event_certification.py` (созданы/изменены стадией F1; в pre-F1 26-эталон не входили; после приёмки F1 защищены; прецедент учёта — `HE_P16_WORK_PACKAGE_SHA256_MANIFEST.txt`: «26 против принятого аудита + отдельно 2 F1-owned»).

## 2. Результаты сверок (каждая точка, до и после изменений)

| Проверка | ДО изменений R1.2 | ПОСЛЕ изменений R1.2 |
|---|---|---|
| A: 26-эталон против W | 26/26 совпадение | 26/26 совпадение |
| C: R1-манифест §2 против W (28) | 28/28 совпадение | 28/28 совпадение |
| D: дерево 654796da против C (28) | 28/28 совпадение | 28/28 совпадение |
| D: дерево 654796da против W (28) | 28/28 совпадение | 28/28 совпадение |
| HASH MISMATCH / BASELINE MISSING | 0 / 0 | 0 / 0 |

Воспроизведение: `python3 /home/z/my-project/scripts/r1_2_protected_audit.py` (read-only скрипт вне репозитория; сверяет A+C+D+W побайтно по SHA-256). Итог скрипта после изменений: **ИТОГО: 28 файлов; OK=28; MISMATCH=0; MISSING=0** (26 VERIFIED UNCHANGED + 2 F1-owned VERIFIED UNCHANGED).

## 3. Обязательная таблица сверки (28 файлов; столбцы — фактические SHA-256)

| Файл | A: 26-эталон F1 | C: R1-манифест §2 (654796d) | D: дерево 654796da | W: текущее рабочее дерево | Статус |
|---|---|---|---|---|---|
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py` | `d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19` | `d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19` | `d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19` | `d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/identity.py` | `1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b` | `1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b` | `1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b` | `1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/persistence.py` | `17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed` | `17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed` | `17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed` | `17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` | VERIFIED UNCHANGED |
| `decision_engine/decision_engine.py` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` | VERIFIED UNCHANGED |
| `decision_engine/decision_input.py` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` | VERIFIED UNCHANGED |
| `exit_contracts/__init__.py` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` | VERIFIED UNCHANGED |
| `exit_contracts/carriers/__init__.py` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | VERIFIED UNCHANGED |
| `exit_contracts/carriers/bar_progression.py` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | VERIFIED UNCHANGED |
| `exit_contracts/errors.py` | `1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b` | `1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b` | `1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b` | `1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b` | VERIFIED UNCHANGED |
| `exit_contracts/exit_result.py` | `ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8` | `ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8` | `ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8` | `ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8` | VERIFIED UNCHANGED |
| `exit_contracts/exit_result_adapter.py` | `7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45` | `7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45` | `7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45` | `7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45` | VERIFIED UNCHANGED |
| `exit_contracts/historical_context.py` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` | VERIFIED UNCHANGED |
| `exit_contracts/position_context.py` | `2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9` | `2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9` | `2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9` | `2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9` | VERIFIED UNCHANGED |
| `exit_contracts/providers/__init__.py` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` | VERIFIED UNCHANGED |
| `exit_contracts/providers/historical_context_provider.py` | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` | VERIFIED UNCHANGED |
| `exit_contracts/providers/position_context_provider.py` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` | VERIFIED UNCHANGED |
| `exit_contracts/state_document.py` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | VERIFIED UNCHANGED |
| `exit_contracts/versioning.py` | `29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200` | `29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200` | `29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200` | `29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200` | VERIFIED UNCHANGED |
| `exit_glue/historical_context_wiring.py` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` | VERIFIED UNCHANGED |
| `exit_glue/position_context_wiring.py` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` | VERIFIED UNCHANGED |
| `historical_engine/carrier_integration.py` | `— (нет в 26-эталоне)` | `bd1527c9b85c63d0c4e4dfda83ec000d6295488920e7cbf148d4bcffd8f87038` | `bd1527c9b85c63d0c4e4dfda83ec000d6295488920e7cbf148d4bcffd8f87038` | `bd1527c9b85c63d0c4e4dfda83ec000d6295488920e7cbf148d4bcffd8f87038` | VERIFIED UNCHANGED (NEWLY PROTECTED, F1-owned) |
| `historical_engine/event_certification.py` | `— (нет в 26-эталоне)` | `333a2b9474c9450df6997d6c6277c46d0ac484141c5f737b9f5edde1dff8a989` | `333a2b9474c9450df6997d6c6277c46d0ac484141c5f737b9f5edde1dff8a989` | `333a2b9474c9450df6997d6c6277c46d0ac484141c5f737b9f5edde1dff8a989` | VERIFIED UNCHANGED (NEWLY PROTECTED, F1-owned) |
| `historical_engine/event_driver.py` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` | VERIFIED UNCHANGED |
| `historical_engine/virtual_integration.py` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` | VERIFIED UNCHANGED |
| `virtual_execution/composition.py` | `d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38` | `d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38` | `d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38` | `d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38` | VERIFIED UNCHANGED |

Итого по таблице: VERIFIED UNCHANGED = 28 (из них NEWLY PROTECTED, F1-owned = 2); HASH MISMATCH = 0; BASELINE MISSING = 0; SCOPE DISCREPANCY (процессуальный) = 1 — см. §4.

## 4. Custody gap — честно вынесено владельцу (НЕ скрыто, НЕ закрыто подменой)

**Подтверждённое происхождение:** 26 файлов 26-эталона — непрерывная цепочка in-repo (аудит F1 → манифесты поставок → R1-манифест §2 → дерево 654796da → HEAD); `event_certification.py = 333a2b94…` дополнительно закреплён in-repo манифестом F1-C02 (`HE_P16_STAGE_F1_CORRECTION_02_SHA256_MANIFEST.txt`: `MODIFIED historical_engine/event_certification.py 333a2b94…`).

**Custody gap (единственный):** `historical_engine/carrier_integration.py = bd1527c9…`. Между F1-C02 (последний зафиксированный манифестом SHA этого файла `034fb54a…`) и R1 (первое in-repo закрепление `bd1527c9…`) файл изменялся собственными коррекциями F1 (C03/03R/03R1 — witness/trust/restore reason codes), однако **финальное интегрированное состояние `bd1527c9…` не зафиксировано ни одним SHA-манифестом в этом интервале** (ограничение D-F1-3 аудита GLM-3, LOW; подтверждено повторной проверкой R1.2: в дереве до 654796da закреплений `bd1527c9…` нет).

Текущее совпадение `bd1527c9…` на точках C/D/W доказывает НЕИЗМЕННОСТЬ ФАЙЛА с момента поставки R1, но НЕ доказывает происхождение этого значения внутри интервала F1-C03..R1. В соответствии с запретами задания («не подменять отсутствующие эталоны текущими значениями», «не объявлять 28/28 доказанными только потому, что значения совпали») gap сохранён как открытый и передан владельцу.

**Форма решения владельца (не выполнялась исполнителем):** формализовать 28-файловый защищённый состав отдельным in-repo манифестом (например, `HE_P16_R1_2_PROTECTED_BASELINE.txt` с эталонными SHA §3), чем единственное недостающее звено закрывается актом принятия владельцем; либо принять документированную реконструкцию custody (D-F1-3, LOW) как достаточную. До решения статус FIX-05 = CUSTODY GAP (28/28 hash-верификация PASS; происхождение одного звена — не доказано из репозитория).

## 5. Неопределённости, сохранённые в отчёте

1. `work/protected_baseline.json` (28-свод, песочница T-0, HEAD 644e58c) — ВНЕ git; недоступен в среде R1.2, поэтому сводка 28/28 в R1.2 опирается на эквивалентные in-repo точки C и D (содержимое §2 манифеста R1 и дерево 654796da побайтно равны; это доказано сверкой C↔D 28/28). Подмена отсутствующего эталона текущими значениями не производилась: эталонные значения взяты из загруженного владельцем манифеста и коммита, а не пересчитаны «на глаз».
2. Windows-среда владельца: побайтность проверена в Linux-песочнице; при первом прогоне владельцем рекомендуется повторить 28/28 (скрипт сверки приложен к поставке как evidence).
3. Ратификация формального 28-манифеста — owner decision (§4).
