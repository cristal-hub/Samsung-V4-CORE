# verification/h7_6_r7/test_python311_compat.py
# SAMSUNG V4 CORE — H7.6 — R7-A — РЕГРЕССИОННЫЙ ТЕСТ СОВМЕСТИМОСТИ
# PRODUCTION-МОДУЛЯ R7 С PYTHON 3.11 (коррекция R7-A, корневая
# причина A).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Дефект (исправлен в durable_persistence/recovery/crosslayer.py):
# многострочное выражение внутри одинарной (не triple) f-строки в
# диагностике N6 парсится только парсером Python 3.12+ (PEP 701);
# на Python 3.11 это SyntaxError: unterminated string literal —
# R7-conftest не импортировался, AST-сканеры R2/R3/R5 падали
# каскадом при обходе production-дерева.
#
# Метод (независимо от версии хоста):
#   1) компиляция исходника текущим интерпретатором (хост-парсер);
#   2) СТАТИЧЕСКИЙ скан PEP 701-конструкций двух классов по всему
#      production-пакету durable_persistence/**:
#        A. не-triple f-строка, занимающая несколько физических
#           строк (многострочное выражение в {...});
#        B. повтор обрамляющей кавычки внутри выражения {...}.
#      На хосте < 3.12 tokenize не возвращает FSTRING_*-токены, но
#      PEP 701-конструкция там и так не токенизируется — сбой
#      tokenize фиксируется как находка (fail-closed);
#   3) на хосте с Python 3.11 — прямая компиляция парсером 3.11
#      (авторитетная проверка); на прочих хостах — ЯВНЫЙ skip.
#
# R7 от AST-сканеров не исключается и не ослабляется: скан п.2
# покрывает ВЕСЬ production-пакет durable_persistence.

import ast
import io
import os
import re
import sys
import tokenize

import pytest

MARKER = pytest.mark.h7_6_r7

pytestmark = MARKER

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_CROSSLAYER_PATH = os.path.join(_REPO_ROOT, "durable_persistence",
                                "recovery", "crosslayer.py")
_PROD_PACKAGE_DIR = os.path.join(_REPO_ROOT, "durable_persistence")

# (kind, строка, колонка, причина) — формат находок сканера.
FSTRING_PROBLEM_KINDS = ("A", "B")


def _read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _production_python_files():
    found = []
    for dirpath, dirnames, filenames in os.walk(_PROD_PACKAGE_DIR):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for fn in sorted(filenames):
            if fn.endswith(".py"):
                found.append(os.path.join(dirpath, fn))
    return sorted(found)


def _fstring_pep701_problems(source):
    """Находки PEP 701-конструкций, непарсируемых Python 3.11.

    A: не-triple f-строка на нескольких физических строках
       (многострочное выражение — только PEP 701 / Python 3.12+);
    B: обрамляющая кавычка f-строки внутри её выражения {...}
       (переиспользование кавычки — только PEP 701 / Python 3.12+).
    На хосте без FSTRING_*-токенов (Python < 3.12) сбой tokenize
    трактуется как находка (fail-closed): 3.11 не смог бы
    токенизировать такой файл вовсе.
    """
    problems = []
    fstring_start = getattr(tokenize, "FSTRING_START", None)
    if fstring_start is None:
        # Хост < 3.12: PEP 701-синтаксис здесь не токенизируется
        # вообще; сбой tokenize = находка класса A.
        try:
            list(tokenize.generate_tokens(io.StringIO(source).readline))
        except (tokenize.TokenError, IndentationError, SyntaxError) as exc:
            problems.append(("A", getattr(exc, "lineno", 1) or 1, 0,
                             "source not tokenizable by host parser "
                             f"(<3.12): {exc}"))
        return problems

    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    depth = 0
    open_start = None
    for tok in tokens:
        if tok.type == fstring_start:
            if depth == 0:
                open_start = tok
            depth += 1
        elif tok.type == getattr(tokenize, "FSTRING_END", None):
            depth -= 1
            if depth == 0 and open_start is not None:
                srow, scol = open_start.start
                erow, ecol = tok.end
                lines = source.splitlines(keepends=True)
                segment = "".join(lines[srow - 1: erow])
                if scol:
                    segment = segment[scol:]
                opened = re.match(
                    r'''(?i)[a-z]*(?:''' + '"""|' + r"'''|" + '"|' + "')",
                    segment)
                triple = bool(opened and
                              opened.group(0).endswith(('"""', "'''")))
                if not triple and erow > srow:
                    problems.append(
                        ("A", srow, scol,
                         "multiline expression in non-triple f-string "
                         "(PEP 701, Python 3.12+ only)"))
                if opened and _quote_reuse(segment, opened.group(0)):
                    problems.append(
                        ("B", srow, scol,
                         "enclosing quote reused inside f-string "
                         "expression (PEP 701, Python 3.12+ only)"))
                open_start = None
    return problems


def _quote_reuse(segment, prefix_quote):
    """True, если обрамляющая кавычка встречается внутри выражений
    {...} f-строки (с учётом вложенных строк и удвоенных скобок)."""
    quote = prefix_quote[-1]
    body_start = len(prefix_quote)
    if segment[body_start:body_start + 2] == quote * 2:
        body_start += 2
    body = segment[body_start:-1]
    if body.endswith(quote):
        body = body[:-1]
    brace = 0
    i, n = 0, len(body)
    while i < n:
        c = body[i]
        if c == "{" and body[i + 1:i + 2] == "{":
            i += 2
            continue
        if c == "}" and body[i + 1:i + 2] == "}":
            i += 2
            continue
        if c == "{":
            brace += 1
            i += 1
            continue
        if c == "}" and brace:
            brace -= 1
            i += 1
            continue
        if brace and c == quote:
            return True
        if brace and c in "'\"":
            q = c
            triple = body[i:i + 3] == q * 3
            j = i + (3 if triple else 1)
            while j < n:
                if body[j] == "\\":
                    j += 2
                    continue
                if body[j] == q and \
                        (not triple or body[j:j + 3] == q * 3):
                    j += 3 if triple else 1
                    break
                j += 1
            i = j
            continue
        i += 1
    return False


def test_crosslayer_compiles_on_host_interpreter():
    """R7 production-модуль компилируется парсером ХОСТА без
    SyntaxError (базовая санити-проверка на любой версии)."""
    source = _read(_CROSSLAYER_PATH)
    compile(source, _CROSSLAYER_PATH, "exec")
    ast.parse(source, filename=_CROSSLAYER_PATH)


def test_no_pep701_only_fstrings_in_production_package():
    """Ни одного PEP 701-конструирования f-строк (классы A/B) во всём
    production-пакете durable_persistence/**: корневая причина A
    (crosslayer.py, диагностика N6) исправлена и не воспроизводится;
    AST-сканеры R2/R3/R5 обязаны уметь парсить всё дерево."""
    findings = []
    for path in _production_python_files():
        for kind, row, col, reason in \
                _fstring_pep701_problems(_read(path)):
            findings.append(
                f"{os.path.relpath(path, _REPO_ROOT)}:"
                f"{row}:{col}: [{kind}] {reason}")
    assert findings == [], \
        "Python 3.11-incompatible f-string syntax:\n" + "\n".join(findings)


def test_crosslayer_compiles_with_real_python311_parser():
    """АВТОРИТЕТНАЯ проверка: на хосте с Python 3.11 модуль
    компилируется РЕАЛЬНЫМ парсером 3.11. На прочих хостах — явный
    skip: статический скан (классы A/B) покрывает ограничение, но не
    заменяет прогона владельцем на Windows/Python 3.11."""
    if sys.version_info[:2] != (3, 11):
        pytest.skip(
            f"PYTHON_311_ONLY: host interpreter is "
            f"{sys.version_info[:2]}; run with py -3.11 for the "
            "authoritative parser check (owner: Windows/Python 3.11)")
    compile(_read(_CROSSLAYER_PATH), _CROSSLAYER_PATH, "exec")
