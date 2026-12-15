# HE-P16 R1.1 — PROTECTED SHA BASELINE RECONCILIATION (Correction 5)

**Замечание аудита R1 №5:** несогласованность между описанием состава protected baseline, фактическим SHA manifest, предыдущим принятым аудитом 26/26, новым отчётом 28/28 и отсутствующим в GitHub-дереве файлом `work/protected_baseline.json`. Это не доказывает изменение защищённых файлов, но доказательная база недостаточно прозрачна.

**Дата:** 2026-12-15. Метод: полная сверка по фактическим источникам; НИ ОДИН hash не переписывался «на глаз»; НОВЫЙ baseline не создавался копированием текущих SHA; protected scope не изменялся.

---

## 1. Ответы на восемь обязательных вопросов исследования

**1. Какие файлы входили в предыдущий baseline 26/26?**
Файл `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt` (в репозитории, принятый аудит F1 Correction 01, HEAD `a747ab68`; повторная проверка Correction 02 на HEAD `237f82df`: 26 PASS / 0 FAIL / 0 SKIP, byte-identical). Состав: 6 файлов H.3 strategy_runtime, 2 decision_engine, 13 exit_contracts (включая 3 providers), 2 exit_glue, 2 historical_engine (event_driver, virtual_integration), 1 virtual_execution/composition.py = **26 файлов**. Это файлы, защищённые ДО F1.

**2. Откуда появился состав 28/28?**
28 = 26 (эталон §1) + **2 F1-owned файла**: `historical_engine/carrier_integration.py` и `historical_engine/event_certification.py`. Эти два файла созданы/изменены самой стадией F1 (не существовали в pre-F1 baseline), поэтому в принятый 26-файловый аудит не входили, но после приёмки F1 стали защищёнными. Манифест поставки HE-P16 (T-0) прямо это фиксирует: `HE_P16_WORK_PACKAGE_SHA256_MANIFEST.txt` — «Baseline: HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt (26 файлов, эталонные SHA приняты); До изменений: 28 файлов hashed; mismatch vs accepted audit: NONE; После изменений: 26/26 PASS; F1-owned (event_certification.py, carrier_integration.py) unchanged: True». Т.е. T-0 сверял 26 файлов против принятого аудита (26/26) и ОТДЕЛЬНО отслеживал 2 F1-owned файла.

**3. Почему отличаются списки файлов?**
Разные эпохи: 26 — snapshot ДО работ F1 (независимо принятый аудит); 28 — актуальный защищённый состав ПОСЛЕ приёмки F1. Списки не противоречат друг другу: 26 — строгое подмножество 28; добавление — только 2 файла, оба с задокументированным происхождением (§7).

**4. Где должен находиться исходный baseline?**
Эталон, принятый аудитом, — в репозитории: `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt` (26 файлов с эталонными SHA) — единственный baseline, происхождение которого закреплено in-repo и приято владельцем. Файл `work/protected_baseline.json` (28 файлов) — **артефакт песочницы поставки** (каталог `/home/z/my-project/work/`, вне git-дерева), сформирован при T-0 на HEAD `644e58c` как рабочий свод 26+F1-owned.

**5. Почему `work/protected_baseline.json` отсутствует в GitHub-дереве?**
Каталог `work/` НИКОГДА не коммитился: `git log --all -- work/` — пусто на всей истории; в дереве `654796da` каталога `work/` нет. Это согласуется со статусом песочницы: в git-дереве находятся только документы поставки и код. Следствие: 28-файловый свод существует в двух формах — JSON в песочнице (фактически) и манифест `HE_P16_R1_SHA256_MANIFEST.txt` §2 в репозитории (зафиксирован поставкой R1 и загружен владельцем в `654796da` — теперь и in-repo).

**6. Какие файлы действительно являются защищёнными?**
28 файлов (26 принятого аудита + 2 F1-owned). Перечень — таблица §3. Расширение scope сверх 28 не производилось и не требуется.

**7. Какие файлы были добавлены в protected scope и на каком основании?**
Только `carrier_integration.py` и `event_certification.py`. Основание: собственные поставки F1 (реализация носителя/сертификации, Corrections 01/02/03R/03R1), после приёмки F1 вошедшие в защищённый контур. Происхождение SHA: `event_certification.py` = `333a2b94…` зафиксирован как post-C02 состояние в `HE_P16_STAGE_F1_CORRECTION_02_SHA256_MANIFEST.txt` (в репозитории): `MODIFIED historical_engine/event_certification.py 333a2b94…` — совпадает с текущим. `carrier_integration.py`: после C02 (`034fb54a…`) файл изменялся собственными коррекциями F1 (C03/03R/03R1 — witness/trust/restore reason codes); **финальное интегрированное состояние `bd1527c9…` не зафиксировано ни одним манифестом между C02 и R1** — это точно найденное аудитом GLM-3 ограничение (D-F1-3: «цепочка custody реконструируется, но последнее звено нигде не закреплено»; grep по репозиторию до R1 — 0 вхождений). Первые in-repo закрепления `bd1527c9…`: `HE_P16_R1_SHA256_MANIFEST.txt` (§2, поставка R1) и дерево `654796da`, загруженное владельцем.

**8. Совпадают ли SHA с достоверным предыдущим эталоном?**
Да, полностью: 26/26 совпадают с принятым 26-эталоном (§3); 2 F1-owned совпадают с `work/protected_baseline.json` (HEAD 644e58c), R1-манифестом и деревом `654796da`; `event_certification.py` дополнительно совпадает с in-repo манифестом F1 C02. Ни одного расхождения хешей не обнаружено на любом срезе.

## 2. Независимые контрольные точки (пересчёт на старте и финале R1.1)

| Контрольная точка | Состав | Результат |
|---|---|---|
| A. Принятый 26-эталон (`HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt`) | 26 | 26/26 VERIFIED UNCHANGED (старт R1.1 и финал R1.1) |
| B. Sandbox-baseline `work/protected_baseline.json` (HEAD 644e58c) | 28 | 28/28 VERIFIED UNCHANGED |
| C. R1-манифест §2 (`HE_P16_R1_SHA256_MANIFEST.txt`, коммит 654796da) | 28 | 28/28 совпадение |
| D. Дерево коммита задания `654796da` (origin/main, загружено владельцем) | 28 | 28/28 VERIFIED UNCHANGED |

Команда воспроизведения: `python3 /home/z/my-project/scripts/r1_1_protected_audit.py` (script вне репозитория, read-only).

## 3. Обязательная таблица сверки (28 файлов)

Столбцы: Файл | Предыдущий baseline (принятый 26-эталон F1; для F1-owned — обозначено) | R1 manifest (654796da) | Текущий SHA | Статус.

| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` | `d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py` | `d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19` | `d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19` | `d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/identity.py` | `1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b` | `1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b` | `1a00ca776300017f76ec77fa99d98f4a8245165d7ac87fd96dcf2819efda7e5b` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/instance.py` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` | `f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/persistence.py` | `17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed` | `17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed` | `17a19bef5cb2a49e467bbe98fc9167728ba2a1b2ac8a35523323deadd10175ed` | VERIFIED UNCHANGED |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/state.py` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` | `312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6` | VERIFIED UNCHANGED |
| `decision_engine/decision_engine.py` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` | `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d` | VERIFIED UNCHANGED |
| `decision_engine/decision_input.py` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` | `d09ab8f688a868545c4fa75dbc9f8e48227006f6351c1cd2905308327aacd8b2` | VERIFIED UNCHANGED |
| `exit_contracts/__init__.py` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` | VERIFIED UNCHANGED |
| `exit_contracts/carriers/__init__.py` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | VERIFIED UNCHANGED |
| `exit_contracts/carriers/bar_progression.py` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | VERIFIED UNCHANGED |
| `exit_contracts/errors.py` | `1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b` | `1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b` | `1333662a91009ed2cb1d38e8891f40432b55f8d77f70ffd1ace2c86a63e4894b` | VERIFIED UNCHANGED |
| `exit_contracts/exit_result.py` | `ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8` | `ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8` | `ff6779ac086aa64df85a7a94d64d122e5c744b98652ef4c5f072d400e913bfd8` | VERIFIED UNCHANGED |
| `exit_contracts/exit_result_adapter.py` | `7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45` | `7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45` | `7d7b18e22200df6cd50be3dba4e58a8dad8e21299e312d14902e3c05a611ab45` | VERIFIED UNCHANGED |
| `exit_contracts/historical_context.py` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` | VERIFIED UNCHANGED |
| `exit_contracts/position_context.py` | `2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9` | `2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9` | `2ab83d2238a7f25b503d75c4595a4be0d732aa1efb6a0868462ee51816b42be9` | VERIFIED UNCHANGED |
| `exit_contracts/providers/__init__.py` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` | VERIFIED UNCHANGED |
| `exit_contracts/providers/historical_context_provider.py` | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` | VERIFIED UNCHANGED |
| `exit_contracts/providers/position_context_provider.py` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` | VERIFIED UNCHANGED |
| `exit_contracts/state_document.py` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | VERIFIED UNCHANGED |
| `exit_contracts/versioning.py` | `29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200` | `29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200` | `29d24eb8852a1821e407b0e32bd81ef0393cca83bf099447297b93515431f200` | VERIFIED UNCHANGED |
| `exit_glue/historical_context_wiring.py` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` | VERIFIED UNCHANGED |
| `exit_glue/position_context_wiring.py` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` | VERIFIED UNCHANGED |
| `historical_engine/carrier_integration.py` | `— (нет в 26-эталоне)` | `bd1527c9b85c63d0c4e4dfda83ec000d6295488920e7cbf148d4bcffd8f87038` | `bd1527c9b85c63d0c4e4dfda83ec000d6295488920e7cbf148d4bcffd8f87038` | NEWLY PROTECTED (F1-owned), VERIFIED UNCHANGED |
| `historical_engine/event_certification.py` | `— (нет в 26-эталоне)` | `333a2b9474c9450df6997d6c6277c46d0ac484141c5f737b9f5edde1dff8a989` | `333a2b9474c9450df6997d6c6277c46d0ac484141c5f737b9f5edde1dff8a989` | NEWLY PROTECTED (F1-owned), VERIFIED UNCHANGED |
| `historical_engine/event_driver.py` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` | VERIFIED UNCHANGED |
| `historical_engine/virtual_integration.py` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` | `f652d5015db6b0f236b7bf6133e489c90cc464f44b2d8243b5630ae80eb4c3d5` | VERIFIED UNCHANGED |
| `virtual_execution/composition.py` | `d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38` | `d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38` | `d5b0cb364c21481df44931ebec0f7813de8bcbd66cdcb3191c8ea1ec956daf38` | VERIFIED UNCHANGED |

## 4. Итоговая классификация результатов

| Статус | Количество | Файлы |
|---|---|---|
| VERIFIED UNCHANGED | **26** | все файлы принятого 26-эталона (полное совпадение хешей на всех 5 контрольных точках) |
| NEWLY PROTECTED (F1-owned), VERIFIED UNCHANGED | **2** | `carrier_integration.py`, `event_certification.py` — см. вопрос 7 |
| BASELINE MISSING | **0** | — |
| HASH MISMATCH | **0** | — |
| SCOPE DISCREPANCY (процессуальный) | **1** | см. §5: отсутствие in-repo закрепления финального состояния F1-owned файла между C02 и R1 (ограничение D-F1-3) |

## 5. Ограничение, честно вынесенное владельцу (REQUIRES OWNER DECISION)

Ни один хеш не изменился — но **происхождение одного элемента 28-состава не закреплено in-repo непрерывной цепочкой манифестов**:

* `historical_engine/carrier_integration.py` = `bd1527c9…`: подтверждено от поставки R1 (654796da, загружена владельцем) и на все контрольные точки R1.1; до R1 — реконструкция custody (C03/03R/03R1 документированы в отчётах, но SHA-манифеста финального состояния не существует; ограничение уже зафиксировано аудитом GLM-3 как D-F1-3, LOW).
* `work/protected_baseline.json` как «эталон» вне репозитория — артефакт песочницы; in-repo эквивалентом является `HE_P16_R1_SHA256_MANIFEST.txt` §2 (теперь в GitHub через 654796da).

**Решение владельца (не выполнялось исполнителем):** формализовать 28-файловый защищённый состав отдельным in-repo манифестом (например, `HE_P16_R1_1_PROTECTED_BASELINE.txt` с эталонными SHA §3) — единственное недостающее звено закрывается принятием этого манифеста владельцем. Исполнитель СОЗНАТЕЛЬНО не создавал такой файл без решения владельца (запрет «нельзя заменять исходный baseline текущим состоянием без доказанного происхождения»; «не смешивать отсутствие baseline с подтверждённым совпадением SHA»).

## 6. Критерий

**Выполнен:** получена воспроизводимая и объяснимая история protected baseline (26-эталон → F1-owned добавления → 28-свод R1 → 28/28 на всех контрольных точках R1.1); самовольных изменений protected scope нет; отсутствие in-repo закрепления одного звена честно вынесено владельцу с конкретной формой решения (§5), не подменено «объявлением текущих SHA эталоном».
