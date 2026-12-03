# SAMSUNG V4 — STAGE H.7.3
# THREAT_AND_FAILURE_ANALYSIS — АНАЛИЗ УГРОЗ И ОТКАЗОВ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Метод:** канон fail-closed V-5 APPROVED — каждая угроза
анализируется по схеме «что угрожает → механизм защиты → где
закреплено → исход при срабатывании». Дополнение к
SAFETY_AND_SECURITY_REVIEW.md существующего набора (не дубликат:
таблица Threat-ID дополнена строками из задания §4.C/§4.G и
соотнесена с реализацией H.7.2.5).

---

## 1. Таблица угроз и механизмов защиты

| Threat-ID | Угроза / отказ | Механизм защиты | Где закреплено | Исход |
|---|---|---|---|---|
| TF-01 | Обход Risk Gate: применение сигнала без вердикта или с allowed=False | apply() принимает ТОЛЬКО пару (DC-5, DC-6); guard 3 `allowed=True` иначе PositionStateError (DC-7 протокол) | VIRTUAL_POSITION_LIFECYCLE §3; PUBLIC_API §2 | переход невозможен; протокольное нарушение аудируется |
| TF-02 | Применение «чужого» вердикта (рассинхрон пары) | guard 2: verdict.signal_sha256 == signal.signal_sha256; decision/signal_kind согласованность | там же; AI-3 | PositionStateError; журнал protocol_violation |
| TF-03 | Двойное применение / двойное открытие от повторной доставки | 4 уровня: advance no-op; state-реестр; diag-дедуп; терминальность+якорная модель | VIRTUAL_POSITION_LIFECYCLE §5; EVENT_PROCESSING §4, §7 | повтор — no-op или контролируемый отказ; позиция не дублируется |
| TF-04 | Ложная «свежесть» контекста (обход F-1) | F-1 строгое равенство на границе Risk Gate (класс B); advance-first протокол glue; запрет батчных контекстов | RISK_GATE_INTEGRATION_CONTRACT §4 | ERROR/RISK_INTEGRITY_VIOLATION (audit-only) или отказ построения контекста |
| TF-05 | Подмена отсутствия данных нулём («нулевой риск») | None ≠ 0; provided_sections декларативность; INDETERMINATE финален и занимает слот (RQ-6/RQ-12) | RISK_GATE_INTEGRATION_CONTRACT §6; AI-13 | INDETERMINATE/диагностика; никогда PERMITTED |
| TF-06 | Устаревшая/синтетическая цена исполнения | обязательная ExecutionPrice OWNER_EXPLICIT; причинность по якорям сигнала (state_version ≥ S.state_version_after; price_source_policy); FORBIDDEN_PRICE_FALLBACKS | ACCOUNTING §3/§8; PD-6 | EXECUTION_PRICE_REJECTED (диагностика; повтор после корректной цены) |
| TF-07 | Look-ahead цена (будущее событие) | причинность LATER_EVENT требует state_version > S.state_version_after И sequence_number > S.sequence_number в той же эпохе; прочие комбинации → PRICE_CAUSALITY_REJECTED | PD-6; контракт provenance | отказ перехода |
| TF-08 | Фиктивный PnL при RESET | RESET_CLEARING: без цены/комиссий/дельты; pnl_unresolved=True; вне win/loss | RESET_AND_RECOVERY §3; PD-11 | CLEARED; отчётность чиста |
| TF-09 | Двойное начисление/списание комиссий | three-notation модель v1.3: accrued (списывается РОВНО ОДИН РАЗ), fees_paid_total (монотонна; сохраняется при RESET), exit_fee (переходная); инварианты статусов | ACCOUNTING §2–§3; CORRECTION-3 | fail-closed при нарушении инварианта сборки |
| TF-10 | Потеря/подмена аудита | append-only журнал; record_sha256/digest; RESET не очищает журнал; расхождение digest = инцидент | EVENT_PROCESSING §8; AI-10 | обнаружение при сверке с Ledger |
| TF-11 | Восстановление из ЧУЖИХ данных (H.3-snapshot как «журнал») | recover() ТОЛЬКО из собственного журнала; I-6; гейт C-1…C-10; подмена запрещена | RESET_AND_RECOVERY §6–§8 | RECOVERY_CONSISTENCY_UNPROVEN (fail-closed) |
| TF-12 | Автоподгонка водяных знаков при расхождении K/J | K>J → BLOCK (автопереход запрещён); K<J → BLOCK (автооткат запрещён); равенство РОВНО | RESET_AND_RECOVERY §8 | BLOCK до внешнего RESET/восстановления |
| TF-13 | Повторное открытие «старой» позиции после RESET | epoch-guard; ключи с stream_epoch_after; терминальность; A+2 advance-гейт | RESET_AND_RECOVERY §4 | отказ/новое вхождение с новым id |
| TF-14 | GAP «угадывается» / обработка пропусков | advance-гейт: v ≠ A+2 при открытии или v > confirmed+1 → GAP_DETECTED; никаких приближений | EVENT_PROCESSING §5; PD-20 | PositionStateError; слой приостановлен до RESET (P-24) |
| TF-15 | CONFLICTING_RESET (две версии одного RESET) | повтор RESET той же эпохи с другим якорем → PositionStateError; разрешение — владелец (NQ-7) | RESET_AND_RECOVERY §4; EVENT_PROCESSING §5 | fail-closed |
| TF-16 | Системное время/случайность в identity | запрет datetime.now/time.*/random в identity-путях; processing_timestamp вне хешей (V-9=B/PD-19); canonical_sha256 детерминирован | ARCHITECTURE §7; AI-14 | AST-гейт при реализации (группа G) |
| TF-17 | Частичная мутация при сбое | проверки до мутаций (guards 0–6); мутации только шаг 9; атомарный переход (журнал + применение одним фактом) | VIRTUAL_POSITION_LIFECYCLE §3; EVENT_PROCESSING §6 | состояние всегда согласовано (I-1…I-4) |
| TF-18 | Развитие ошибок в «тихие» пермиссивные дефолты | закрытые словари причин; никакого fallback; каждая недоступность — явный диагностический исход | ERROR_MODEL §2.6, §4 | диагностируемый отказ |
| TF-19 | Незаметное расширение словарей/kinds | закрытые реестры; расширение = отдельное решение владельца | ERROR_MODEL §4; PUBLIC_API §4 | fail-closed при неизвестном значении |
| TF-20 | Обратное влияние VPM на вердикты | VPM не вызывает check(), не хранит RiskProfile, не имеет копий риск-групп | RISK_GATE_INTEGRATION_CONTRACT §8–§9 | структурно невозможно |
| TF-21 | Брокерское исполнение/ордера/сеть/секреты | вне пакета: N-12 → H.7.5; запрещённые импорты; stdlib-only; no I/O | ARCHITECTURE §5, §8 | AST-гейт (группа G); FORCE_TRADE отсутствует |
| TF-22 | Утечка приватных полей принятых пакетов | только публичные API (as_dict/публичные поля); S-12 | ARCHITECTURE §5 | контроль группы G |
| TF-23 | Сбой между записью журнала и ответом caller'у | state-реестр: повтор apply → PositionStateError; is_applied()/transition_for() для идемпотентного распознавания «уже применено» | EVENT_PROCESSING §9 | корректное состояние; без двойного применения |
| TF-24 | INDETERMINATE-слот блокирует эпоху навсегда | это ДОКУМЕНТИРОВАННОЕ следствие RQ-6 (финальный вердикт); снятие — только RESET владельцем; фиксируется в OWNER_DECISION_MATRIX (принято) | RISK_GATE_INTEGRATION_CONTRACT §6–§7 | осознанный fail-closed, не дефект |

## 2. Классы отказов и реакция (сводно)

| Класс | Реакция | Восстановление |
|---|---|---|
| caller-error (структура ввода) | исключение без эффектов | повтор после исправления |
| протокол (связка/порядок/эпоха) | StateError + protocol_violation | внешний RESET владельцем |
| данные владельца недоступны | диагностический исход | повтор после появления данных |
| конфигурация | ConfigError при конструировании | исправление политики |
| изолированный дефект сборки | EvaluationError (audit-only) | продолжение независимых элементов |
| сбой процесса | UNRECOVERED | recover() из собственного журнала |
| расхождение восстановления | BLOCK / UNPROVEN | внешний RESET или новое согласованное восстановление |

## 3. Соответствие SAFETY-обязательствам H.7.2

* F-1 не ослабляется (TF-04) — зеркально требованию H.7.2
  (не ослаблять предикат свежести).
* Классы A/B зеркалируются в guards 1–2/классификации
  ERROR_MODEL §2.1–§2.3 — семантика совпадает с
  DATA_CONTRACTS_H7_2 §5.2/§5.3.
* RQ-10 (никаких собственных механизмов приостановки сверх
  принятых) — ERROR_MODEL §5.
* PERMITTED ≠ позиция (AI-1) — сквозной инвариант всех документов.

## 4. Остаточные риски (осознанные границы v1)

1. in-memory журнал v1: потеря процесса без внешней персистентности
   = потеря in-memory журнала → UNRECOVERED до H.7.6 (PD-13 —
   принято; glue может вести копию через публичный API, если
   решит владелец).
2. Bootstrap-эпохи 1 не имеет абсолютного якоря (NQ-3 смягчает
   аудитом).
3. Качество price_source_policy — ответственность provider'а
   (VPM фиксирует label, владелец аудирует provider — PD-6).
4. INDETERMINATE-слот (TF-24) делает эпоху «однопроходной» по
   сигналам с неполными данными — принятое следствие RQ-6, требует
   дисциплины provisioning данных адаптером.
5. Кросс-экземплярная экспозиция не видна Risk Gate (PD-10) —
   осознанное ограничение scope.
