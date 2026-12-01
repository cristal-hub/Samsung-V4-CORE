# decision_engine/decision_state.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Состояние решений (P-13/P-19).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Состояние CROSSES принадлежит ИСКЛЮЧИТЕЛЬНО H.6 DecisionState;
# H.3 RuntimeState не изменяется. Состояние только в памяти процесса:
# никакого I/O, никакого системного времени, никакой случайности.
#
# P-13.0: внешний ключ состояния
#   (runtime_instance_id, stream_epoch, condition_key), где
#   condition_key = (condition_id, instance_id, output_name, operator,
#   operand_param|NO_OPERAND_MARKER). Сокращённые ключи запрещены.
# P-13.4: kind="reset" → удаление всех записей экземпляра.
# P-13.6: контроль множества condition_key (запись чужого ключа —
#   DecisionStateError).
# P-13.7: при INDETERMINATE предыдущее наблюдение СОХРАНЯЕТСЯ.
# P-19: дедуп (runtime_instance_id, stream_epoch, event_id) →
#   DecisionStateError + приостановка решений до внешнего сброса.

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Set, Tuple

from decision_engine.errors import DecisionStateError


class DecisionState:
    """Состояние решений H.6 в памяти процесса (P-13).

    Изоляция по runtime_instance_id — первый уровень внешнего ключа;
    stream_epoch — второй уровень; условие — полный кортеж P-13.0.
    """

    def __init__(self) -> None:
        # (runtime_instance_id, stream_epoch, condition_key) → prev-запись
        self._prev: Dict[Tuple[str, int, Tuple], Mapping[str, Any]] = {}
        # (runtime_instance_id, stream_epoch, event_id) — дедуп P-19
        self._seen_events: Set[Tuple[str, int, str]] = set()
        # runtime_instance_id → причина приостановки решений
        self._suspended: Dict[str, str] = {}
        # Множество допустимых condition_key (P-13.6а); None — не задано
        self._expected_keys: Optional[frozenset] = None

    # --- ожидаемое множество ключей (P-13.6) ----------------------------

    def register_expected_condition_keys(self, keys) -> None:
        """Фиксация множества condition_key, выведенного из замороженных
        DefinitionDocument + DecisionConfig при конструировании
        движка. Повторная фиксация с иным множеством —
        DecisionStateError (расхождение ключей при повторном прогоне,
        P-13.6)."""
        key_set = frozenset(keys)
        if self._expected_keys is not None and \
                self._expected_keys != key_set:
            raise DecisionStateError(
                "расхождение множества condition_key при повторной "
                "фиксации (P-13.6): существующее "
                f"{len(self._expected_keys)} ключей, новое "
                f"{len(key_set)}")
        self._expected_keys = key_set

    def _check_expected_key(self, condition_key: Tuple) -> None:
        if self._expected_keys is not None and \
                condition_key not in self._expected_keys:
            raise DecisionStateError(
                f"запись состояния под чужим condition_key "
                f"{condition_key!r} (P-13.6: множество ключей "
                "фиксировано замороженными входами)")

    # --- prev-наблюдения CROSSES -----------------------------------------

    def get_prev(self, runtime_instance_id: str, stream_epoch: int,
                 condition_key: Tuple) -> Optional[Mapping[str, Any]]:
        """Чтение предыдущего наблюдения ТОЛЬКО по полному внешнему ключу.

        Записи чужой эпохи/экземпляра недостижимы структурно (P-13.0);
        отсутствие записи — штатный первый случай (P-14)."""
        return self._prev.get(
            (runtime_instance_id, stream_epoch, condition_key))

    def store_prev(self, runtime_instance_id: str, stream_epoch: int,
                   condition_key: Tuple, *, prev_value: Any,
                   prev_operand_value: Any, prev_event_id: str,
                   prev_sequence_number: int) -> None:
        """Запись/обновление prev-наблюдения (P-13.1).

        Вызывается после КАЖДОГО вычислимого решения CROSSES_* (исход
        TRUE или FALSE — P-13.7); при INDETERMINATE запись сохраняется
        (вычислитель не вызывает store)."""
        self._check_expected_key(condition_key)
        record = {
            "prev_value": prev_value,
            "prev_operand_value": prev_operand_value,
            "prev_event_id": prev_event_id,
            "prev_sequence_number": prev_sequence_number,
        }
        self._prev[(runtime_instance_id, stream_epoch, condition_key)] = record

    def condition_keys(self, runtime_instance_id: str) -> Tuple[Tuple, ...]:
        """Множество condition_key записей экземпляра (сверка P-13.6)."""
        keys = {key for (rid, _epoch, key) in self._prev
                if rid == runtime_instance_id}
        return tuple(sorted(keys, key=repr))

    def instance_records(self, runtime_instance_id: str) -> int:
        """Число записей состояния экземпляра (диагностика/тесты)."""
        return sum(1 for (rid, _e, _k) in self._prev
                   if rid == runtime_instance_id)

    # --- дедуп событий (P-19) ---------------------------------------------

    def register_event(self, runtime_instance_id: str, stream_epoch: int,
                       event_id: str) -> None:
        """Регистрация обработанного события; повтор — DecisionStateError.

        Это защита уровня 2 тройной системы P-19: повторная попытка
        построить решение по тому же ключу сигнализирует о дефекте
        ЗАПУСКА, поэтому решения экземпляра приостанавливаются до
        внешнего сброса владельцем."""
        key = (runtime_instance_id, stream_epoch, event_id)
        if key in self._seen_events:
            self.suspend(
                runtime_instance_id,
                f"дубликат события {event_id!r} в stream_epoch "
                f"{stream_epoch} (P-19)")
            raise DecisionStateError(
                f"повторное решение по (runtime_instance_id="
                f"{runtime_instance_id!r}, stream_epoch={stream_epoch}, "
                f"event_id={event_id!r}) запрещено (P-19); решения "
                "экземпляра приостановлены до внешнего сброса")
        self._seen_events.add(key)

    def event_seen(self, runtime_instance_id: str, stream_epoch: int,
                   event_id: str) -> bool:
        key = (runtime_instance_id, stream_epoch, event_id)
        return key in self._seen_events

    # --- RESET и приостановка (P-13.4/P-24) --------------------------------

    def on_reset(self, runtime_instance_id: str) -> int:
        """Сброс состояния экземпляра по исходу kind="reset" (P-13.4).

        Удаляет ВСЕ записи экземпляра (prev и реестр событий) и
        снимает приостановку (внешний сброс владельцем). Журнал решений
        НЕ очищается (append-only). H.3 lifecycle не затрагивается."""
        removed = self.instance_records(runtime_instance_id)
        stale = [k for k in self._prev if k[0] == runtime_instance_id]
        for key in stale:
            del self._prev[key]
        self._seen_events = {
            k for k in self._seen_events
            if k[0] != runtime_instance_id}
        self._suspended.pop(runtime_instance_id, None)
        return removed

    def suspend(self, runtime_instance_id: str, reason: str) -> None:
        """Приостановка решений экземпляра (P-24): после
        DecisionStateError новые decide() отклоняются до явного
        внешнего сброса владельцем."""
        self._suspended[runtime_instance_id] = reason

    def is_suspended(self, runtime_instance_id: str) -> bool:
        return runtime_instance_id in self._suspended

    def suspension_reason(self, runtime_instance_id: str) -> Optional[str]:
        return self._suspended.get(runtime_instance_id)

    def clear_suspension(self, runtime_instance_id: str) -> None:
        """Явный внешний пересброс владельцем (P-24): снятие
        приостановки БЕЗ очистки истории. Метод собственного состояния
        H.6 — не lifecycle-операция H.3."""
        self._suspended.pop(runtime_instance_id, None)

    def snapshot(self) -> Mapping[str, Any]:
        """Детерминированный снимок состояния (диагностика/тесты).

        Порядок ключей отсортирован — независимость от порядка
        вставки."""
        prev_items = [
            {"runtime_instance_id": rid, "stream_epoch": epoch,
             "condition_key": [repr(c) for c in key], "record": record}
            for (rid, epoch, key), record in sorted(
                self._prev.items(), key=lambda kv: (kv[0][0], kv[0][1],
                                                    repr(kv[0][2])))
        ]
        seen = sorted(f"{rid}|{epoch}|{eid}"
                      for (rid, epoch, eid) in self._seen_events)
        suspended = dict(sorted(self._suspended.items()))
        return {"prev": prev_items, "seen_events": seen,
                "suspended": suspended}
