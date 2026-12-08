##############################################################################
# Лабораторная работа 4 по дисциплине ЛОИС
# Выполнена студентами группы <номер группы> БГУИР: <ФИО>, <ФИО>, <ФИО>
# Назначение файла: модульные тесты программы lab4_variant3.py (t-норма,
#   разбор файла, поиск решений, сверка с полным перебором, меню, ручной
#   ввод, справка).
#   Запуск: python test_lab4_variant3.py [-v]
# Версия 1.1 (08.12.2026): тесты меню, ручного ввода и справки.
#   Ранее: 1.0 - первая версия.
#
# Авторство:
#   Собственная разработка: все тесты и эталонная проверка oracle_ok.
#   Библиотеки Python - [11], [12].
#
# Использованные материалы:
#   [5] Wikipedia. T-norm. https://en.wikipedia.org/wiki/T-norm
#   [11] Python 3, модуль unittest:
#       https://docs.python.org/3/library/unittest.html
#   [12] Python 3, модуль unittest.mock:
#       https://docs.python.org/3/library/unittest.mock.html
#   (номер [5] совпадает со списком в lab4_variant3.py)
##############################################################################

import contextlib
import io
import itertools
import os
import random
import tempfile
import unittest
from fractions import Fraction as F
from unittest import mock

import lab4_variant3 as L

# Папка с готовыми базами знаний рядом с программой.
KB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "knowledge_base")


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------
def kb(name):
    """Путь к готовой базе знаний по имени файла."""
    return os.path.join(KB_DIR, name)


def oracle_ok(a, table, b):
    """Эталонная проверка "в лоб": подходит ли набор a под все уравнения.
    Записана независимо от программы (без U и покрытий)."""
    for j in range(len(b)):
        best = F(0)
        for i in range(len(a)):
            best = max(best, a[i] + table[j][i] - 1, F(0))
        if best != b[j]:
            return False
    return True


def in_boxes(a, boxes):
    """Принадлежит ли набор a объединению ящиков."""
    return any(all(lo <= x <= hi for x, (lo, hi) in zip(a, box))
               for box in boxes)


def run_dialog(inputs):
    """Запускает main() с подменой ввода. Возвращает (код, вывод)."""
    it = iter(inputs)

    def fake_input(prompt=""):
        try:
            value = next(it)
        except StopIteration:
            raise EOFError
        print(prompt + value)
        return value

    buf = io.StringIO()
    with mock.patch("builtins.input", fake_input), \
            contextlib.redirect_stdout(buf):
        code = L.main()
    return code, buf.getvalue()


# ---------------------------------------------------------------------------
# 1. t-норма
# ---------------------------------------------------------------------------
class TestTNorm(unittest.TestCase):
    """Граничное произведение max(0, a + b - 1)."""

    def test_known_values(self):
        cases = [("0.9", "0.8", "0.7"), ("0.5", "0.5", "0"),
                 ("1", "0.4", "0.4"), ("0", "1", "0")]
        for a, b, expected in cases:
            self.assertEqual(L.t_norm(F(a), F(b)), F(expected))

    def test_commutative(self):
        grid = [F(i, 10) for i in range(11)]
        for a, b in itertools.product(grid, grid):
            self.assertEqual(L.t_norm(a, b), L.t_norm(b, a))


# ---------------------------------------------------------------------------
# 2. Разбор файла
# ---------------------------------------------------------------------------
GOOD = "P\n\ny1 y2\n0.7 0.5\n\nx1 x2\n0.9 0.6\n0.5 0.9\n"


class TestParse(unittest.TestCase):
    """Чтение базы знаний по грамматике."""

    def test_good(self):
        name, xs, ys, b, table = L.parse_kb(GOOD)
        self.assertEqual((name, xs, ys), ("P", ["x1", "x2"], ["y1", "y2"]))
        self.assertEqual(b, [F("0.7"), F("0.5")])
        self.assertEqual(table, [[F("0.9"), F("0.6")], [F("0.5"), F("0.9")]])

    def test_rule_first_order(self):
        text = "P\n\nx1 x2\n0.9 0.6\n0.5 0.9\n\ny1 y2\n0.7 0.5\n"
        self.assertEqual(L.parse_kb(text), L.parse_kb(GOOD))

    def test_extra_spaces_and_crlf(self):
        text = GOOD.replace(" ", "   ").replace("\n", "\r\n")
        self.assertEqual(L.parse_kb(text), L.parse_kb(GOOD))

    def test_one_by_one(self):
        name, xs, ys, b, table = L.parse_kb("P\n\ny\n0.5\n\nx\n0.8\n")
        self.assertEqual((xs, ys, b, table), (["x"], ["y"], [F("0.5")],
                                              [[F("0.8")]]))

    def test_degree_formats(self):
        for good in ("0", "1", "0.5", "1.0", "1.000", "0.125"):
            self.assertEqual(L.parse_degree(good), F(good))
        for bad in ("1.5", "-0.1", "0,5", ".5", "1.", "0.", "1/2", "1e-1",
                    "2", "a", ""):
            with self.assertRaises(L.InputError, msg=bad):
                L.parse_degree(bad)

    def test_errors(self):
        bad_texts = {
            "нет пустой строки после имени":
                "P\ny1\n0.5\n\nx1\n0.8\n",
            "один блок": "P\n\ny1\n0.5\n",
            "плохое имя предиката": "1P\n\ny1\n0.5\n\nx1\n0.8\n",
            "плохое имя элемента": "P\n\ny_1\n0.5\n\nx1\n0.8\n",
            "повтор элементов": "P\n\ny1\n0.5\n\nx1 x1\n0.8 0.8\n",
            "мало чисел в следствии": "P\n\ny1 y2\n0.5\n\nx1\n0.8\n0.8\n",
            "степень вне [0, 1]": "P\n\ny1\n1.5\n\nx1\n0.8\n",
            "мало строк в таблице":
                "P\n\ny1 y2\n0.5 0.5\n\nx1 x2 x3\n0.8 0.8 0.8\n",
            "мало чисел в строке таблицы":
                "P\n\ny1\n0.5\n\nx1 x2\n0.8\n",
            "пустой файл": "",
        }
        for why, text in bad_texts.items():
            with self.subTest(why):
                with self.assertRaises(L.InputError):
                    L.parse_kb(text)

    def test_too_many_elements(self):
        xs = " ".join(f"x{i}" for i in range(L.MAX_ELEMENTS + 1))
        row = " ".join("0.5" for _ in range(L.MAX_ELEMENTS + 1))
        with self.assertRaises(L.InputError):
            L.parse_kb(f"P\n\ny1\n0.5\n\n{xs}\n{row}\n")

    def test_load_errors(self):
        with self.assertRaises(L.InputError):
            L.load_kb("no_such_file.txt")
        with tempfile.NamedTemporaryFile("wb", suffix=".txt",
                                         delete=False) as f:
            f.write(b"\xff\xfe\x00bad")
        try:
            with self.assertRaises(L.InputError):
                L.load_kb(f.name)
        finally:
            os.remove(f.name)


# ---------------------------------------------------------------------------
# 3. Поиск решений
# ---------------------------------------------------------------------------
class TestSolve(unittest.TestCase):
    """Ответы на заранее посчитанных примерах и сверка с перебором."""

    def solve_text(self, text):
        name, xs, ys, b, table = L.parse_kb(text)
        return L.solve(table, b, len(xs))

    def test_union_of_two_boxes(self):
        boxes = self.solve_text(
            "P\n\ny1 y2\n0.7 0.5\n\nx1 x2 x3\n0.9 0.6 0.8\n0.5 0.9 0.7\n")
        self.assertEqual(sorted(boxes), sorted([
            ((F("0.8"),) * 2, (F("0.6"),) * 2, (F(0), F("0.8"))),
            ((F("0.8"),) * 2, (F(0), F("0.6")), (F("0.8"),) * 2)]))

    def test_single_box(self):
        boxes = self.solve_text(
            "P\n\ny1 y2\n0.6 0.3\n\nx1 x2\n0.7 0.5\n0.4 0.8\n")
        self.assertEqual(boxes, [((F("0.9"),) * 2, (F(0), F("0.5")))])

    def test_no_solution(self):
        self.assertEqual(self.solve_text("P\n\ny1\n0.5\n\nx1 x2\n0.3 0.4\n"),
                         [])

    def test_zero_consequence(self):
        boxes = self.solve_text(
            "P\n\ny1 y2\n0 0\n\nx1 x2 x3\n0.9 0.6 0.8\n0.5 0.9 0.7\n")
        self.assertEqual(len(boxes), 1)
        self.assertTrue(all(lo == 0 for lo, hi in boxes[0]))

    def test_one_variable_is_always_one_interval(self):
        """С одной переменной решение - один ящик или пусто (ответ на
        контрольный вопрос 3: нужно не меньше двух переменных)."""
        grid = [F(i, 10) for i in range(11)]
        for r, b in itertools.product(grid, grid):
            boxes = L.solve([[r]], [b], 1)
            self.assertLessEqual(len(boxes), 1)

    def test_two_variables_can_give_union(self):
        boxes = L.solve([[F("0.8"), F("0.8")]], [F("0.5")], 2)
        self.assertEqual(len(boxes), 2)

    def test_no_box_inside_another(self):
        rnd = random.Random(7)
        for _ in range(100):
            table, b, n = random_task(rnd)
            boxes = L.solve(table, b, n)
            for p, q in itertools.permutations(boxes, 2):
                self.assertFalse(L.inside(p, q))

    def test_against_brute_force(self):
        """Для случайных задач набор подходит под уравнения тогда и только
        тогда, когда он лежит в найденном объединении ящиков. Проверяются
        все наборы с шагом 0.05 (границы ящиков лежат на сетке 0.1)."""
        rnd = random.Random(2026)
        grid = [F(i, 20) for i in range(21)]
        for _ in range(60):
            table, b, n = random_task(rnd, max_n=3)
            boxes = L.solve(table, b, n)
            for a in itertools.product(grid, repeat=n):
                self.assertEqual(in_boxes(a, boxes), oracle_ok(a, table, b),
                                 msg=f"{table} {b} {a}")


def random_task(rnd, max_n=5):
    """Случайная задача: таблица m x n и следствие со степенями из сетки 0.1.
    Следствие часто строится из случайного набора, чтобы решения были."""
    n, m = rnd.randint(1, max_n), rnd.randint(1, 3)
    table = [[F(rnd.randint(0, 10), 10) for _ in range(n)] for _ in range(m)]
    if rnd.random() < 0.7:
        a = [F(rnd.randint(0, 10), 10) for _ in range(n)]
        b = [max([F(0)] + [a[i] + table[j][i] - 1 for i in range(n)])
             for j in range(m)]
    else:
        b = [F(rnd.randint(0, 10), 10) for _ in range(m)]
    return table, b, n


# ---------------------------------------------------------------------------
# 4. Готовые базы знаний и диалог
# ---------------------------------------------------------------------------
class TestFilesAndDialog(unittest.TestCase):
    """Файлы из папки knowledge_base."""

    def test_all_files_load_and_solve(self):
        for name in sorted(os.listdir(KB_DIR)):
            with self.subTest(name):
                _, xs, ys, b, table = L.load_kb(kb(name))
                L.solve(table, b, len(xs))

    def test_both_orders_give_same_answer(self):
        a = L.load_kb(kb("01_union_of_two.txt"))
        b = L.load_kb(kb("02_rule_first.txt"))
        self.assertEqual(a, b)


MANUAL = ["P", "y1 y2", "0.7 0.5", "x1 x2 x3", "0.9 0.6 0.8", "0.5 0.9 0.7"]


class TestDialog(unittest.TestCase):
    """Меню, ручной ввод, справка (ввод подменяется списком строк)."""

    def test_manual_input_gives_same_answer_as_file(self):
        code, out = run_dialog(["1"] + MANUAL + ["нет"])
        self.assertEqual(code, 0)
        self.assertIn("объединение 2 множеств", out)
        self.assertIn("(0.8, 0.6, [0, 0.8])", out)
        self.assertIn("(0.8, [0, 0.6], 0.8)", out)

    def test_manual_input_echoes_condition(self):
        _, out = run_dialog(["1"] + MANUAL + ["нет"])
        self.assertIn("Условие задачи", out)
        self.assertIn("0.9 0.6 0.8", out)

    def test_manual_bad_degree_shows_arrow_and_retries(self):
        inputs = ["1", "P", "y1 y2", "0.7 1.5", "0.7 0.5", "x1 x2 x3",
                  "0.9 0.6 0.8", "0.5 0.9 0.7", "нет"]
        _, out = run_dialog(inputs)
        self.assertIn("'1.5' - не степень принадлежности", out)
        self.assertIn("        ^", out)       # стрелка под числом 1.5
        self.assertIn("(0.8, 0.6, [0, 0.8])", out)

    def test_manual_wrong_count_and_bad_names_retry(self):
        inputs = ["1", "1P", "P", "y1 y1", "y1 y2", "0.7", "0.7 0.5",
                  "x1 x_2", "x1 x2 x3", "0.9 0.6", "0.9 0.6 0.8",
                  "0.5 0.9 0.7", "нет"]
        _, out = run_dialog(inputs)
        self.assertIn("неверное имя предиката", out)
        self.assertIn("повторяется", out)
        self.assertIn("должно быть чисел: 2", out)
        self.assertIn("неверное имя элемента", out)
        self.assertIn("должно быть чисел: 3", out)
        self.assertIn("(0.8, 0.6, [0, 0.8])", out)

    def test_manual_no_solution(self):
        _, out = run_dialog(["1", "P", "y1", "0.5", "x1 x2", "0.3 0.4",
                             "нет"])
        self.assertIn("Решений нет", out)

    def test_choose_ready_base(self):
        _, out = run_dialog(["2", "3", "нет"])
        self.assertIn("03_one_box.txt", out)
        self.assertIn("(0.9, [0, 0.5])", out)

    def test_ready_base_bad_number_retries(self):
        _, out = run_dialog(["2", "99", "abc", "", "0"])
        self.assertEqual(out.count("Ошибка: введите число от 1 до"), 2)

    def test_file_by_path_and_quotes(self):
        _, out = run_dialog(["3", f'"{kb("01_union_of_two.txt")}"', "нет"])
        self.assertIn("объединение 2 множеств", out)

    def test_file_error_then_retry(self):
        _, out = run_dialog(["3", "missing.txt", kb("04_no_solution.txt"),
                             "нет"])
        self.assertIn("не найден", out)
        self.assertIn("Решений нет", out)

    def test_help(self):
        _, out = run_dialog(["4", "0"])
        self.assertIn("--- Справка ---", out)
        self.assertIn("Как читать ответ", out)

    def test_wrong_menu_choice(self):
        _, out = run_dialog(["7", "", "0"])
        self.assertIn("Ошибка: введите 0, 1, 2, 3 или 4", out)

    def test_solve_again(self):
        _, out = run_dialog(["2", "4", "да", "2", "3", "нет"])
        self.assertIn("Решений нет", out)
        self.assertIn("(0.9, [0, 0.5])", out)

    def test_yes_no_retry(self):
        _, out = run_dialog(["2", "4", "может", "нет"])
        self.assertIn("ответьте 'да' или 'нет'", out)

    def test_exit_and_eof(self):
        code, _ = run_dialog(["0"])
        self.assertEqual(code, 0)
        code, out = run_dialog([])
        self.assertEqual(code, 0)
        self.assertIn("прерван", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)